#!/usr/bin/env python
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
# encoding: utf-8
"""
sync.py

This script will download all data for given period; if not given - last 14 days.
"""
import logging
import threading
from datetime import date
from xmlrpc.client import boolean

from sqlalchemy import func

from app.fn import synchronous


class PVStatsSync:
  """Main class for all operations with MojLicznik.Energa-Operator

  Args:
      tenant_id (str): ID of the tenant
  """
  schedule_lock=threading.RLock()
  syncing_lock=threading.RLock()

  def __init__(self, tenant_uuid):
    from app.ingest.energa import EnergaAPI
    from app.ingest.solaredge import SolarEdgeV2Client
    from app.models.service import EnergaModel, SolaredgeModel
    from app.models.tenant import ProfileModel

    self.tenant_uuid = tenant_uuid
    self.tenant = ProfileModel.query.filter_by(tenant_uuid=tenant_uuid).first()
    self.tenant_id = self.tenant.id

    if not self.tenant.is_demo:
      from app.config import CONFIG
      self.energa_credentials =  EnergaModel.query.filter_by(tenant_id=self.tenant_id).first()
      self.solaredge_credentials = SolaredgeModel.query.filter_by(tenant_id=self.tenant_id).first()
      self.energa_api = EnergaAPI(login=self.energa_credentials.login, password=self.energa_credentials.password, tenant_uuid=tenant_uuid)
      self.solaredge_api = None
      if self.solaredge_credentials is not None and self.solaredge_credentials.auth_mode != 'v1_legacy':
        self.solaredge_api = SolarEdgeV2Client(
          self.solaredge_credentials,
          on_tokens_updated=self._save_solaredge_tokens,
          daily_call_cap=CONFIG.SOLAREDGE_DAILY_CALL_CAP,
          client_id=CONFIG.SOLAREDGE_CLIENT_ID,
          client_secret=CONFIG.SOLAREDGE_CLIENT_SECRET,
          token_url=CONFIG.SOLAREDGE_TOKEN_URL,
          timezone=CONFIG.DATE_TIMEZONE,
        )

  def _save_solaredge_tokens(self, credentials):
    """Persists rotated SolarEdge tokens"""
    from app.models import DB
    DB.session.add(credentials)
    DB.session.commit()

  def __del__(self):
    """Clean up on finish
    """
    if hasattr(self, 'energa_credentials'):
      del self.energa_credentials
    if hasattr(self, 'solaredge_credentials'):
      del self.solaredge_credentials
    if hasattr(self, 'energa_api'):
      del self.energa_api
    if hasattr(self, 'solaredge_api'):
      del self.solaredge_api

  def _get_data_from_energa(self, day):
    """Returns 1 hour resolution data for given day from Energa

    Args:
        day (str): Day for which retrieve data

    Returns:
        list: of {'ts', 'zone*', ..., 'producer'}
    """
    import time

    try:
      producer_data = self.energa_api.load_data(day, is_producer=True)
      time.sleep(1)
      consumer_data = self.energa_api.load_data(day, is_producer=False)

      return [*producer_data, *consumer_data]
    except Exception as e: # pylint: disable=broad-except
      logging.warning("Problem loading data from Energa for tenant ID = %s; %s", self.tenant_id, e)
      return None

  def _get_data_from_solaredge(self, day, end_day=None):
    """Returns 15 min resolution data for given day or date range from SolarEdge

    Args:
        day (date | str): Start day for which retrieve data
        end_day (date | str, optional): End day (inclusive) for multi-day window

    Returns:
        list: of {'ts', 'value'} map
    """
    if self.solaredge_api is None:
      logging.warning("SolarEdge V2 credentials missing or legacy for tenant ID = %s; reconnect required", self.tenant_id)
      return None
    try:
      return self.solaredge_api.get_energy_15min(self.solaredge_credentials.site_id, day, end_day=end_day)
    except Exception as e: # pylint: disable=broad-except
      logging.warning("Problem loading data from SolarEdge for tenant ID = %s; %s", self.tenant_id, e)
      return None

  @synchronous('syncing_lock')
  def sync(self, start_date=None, end_date=None, initialize=False) -> tuple[date, date, str]:
    """Getting data between start and end date
    """
    if self.tenant.is_demo:
      from app.demo import sync_data
      return sync_data(self.tenant, initialize)
    else:
      from datetime import datetime, timedelta

      from app.config import CONFIG
      from app.db import add_data, check_sync_status, get_last_full_day, list_full_days, sync_calculations

      se_calls_start = getattr(self.solaredge_api, 'calls_made', None)

      if initialize:
        from app.models import DB
        from app.models.pv import EnergaModel, EnergaStorageModel, EnergyModel, SolarEdgeModel

        EnergaModel.query.filter_by(tenant_id=self.tenant_id).delete(synchronize_session=False)
        EnergaStorageModel.query.filter_by(tenant_id=self.tenant_id).delete(synchronize_session=False)
        EnergyModel.query.filter_by(tenant_id=self.tenant_id).delete(synchronize_session=False)
        SolarEdgeModel.query.filter_by(tenant_id=self.tenant_id).delete(synchronize_session=False)

        DB.session.commit()

        try:
          if self.solaredge_api is None:
            raise ValueError('SolarEdge V2 credentials missing or legacy')
          period_start, period_end = self.solaredge_api.get_data_period(self.solaredge_credentials.site_id)
          start_date, end_date = str(period_start), str(period_end)
        except Exception as e: # pylint: disable=broad-except
          logging.warning("Problem loading SolarEdge site data period for tenant ID = %s; %s", self.tenant_id, e)
          return None, None, 'SolarEdge:-1'

      ONE_DAY = timedelta(days=1)
      TODAY = date.today()

      dt_last_full_date = get_last_full_day(self.tenant_id)

      logging.info('Syncing data for %s with last full day = %s', self.tenant_id, dt_last_full_date)

      dt_start_date = TODAY - timedelta(days = 14) if start_date is None else datetime.strptime(start_date, CONFIG.DATE_FORMAT).date()
      dt_end_date = TODAY - ONE_DAY if end_date is None else datetime.strptime(end_date, CONFIG.DATE_FORMAT).date()

      if dt_end_date > TODAY:
        dt_end_date = TODAY
      if not initialize and dt_last_full_date is not None and dt_last_full_date <= dt_start_date:
        dt_start_date = dt_last_full_date + ONE_DAY
      if dt_start_date > dt_end_date:
        dt_start_date = dt_end_date

      energa_dates = list_full_days(dt_start_date, 'energa', self.tenant_id)
      solaredge_dates = set(list_full_days(dt_start_date, 'solaredge', self.tenant_id))

      from app.ingest.solaredge import quarter_hour_chunks
      max_se_calls = CONFIG.SOLAREDGE_MAX_CALLS_PER_SYNC
      se_calls_made = 0
      actual_end_date = dt_end_date

      dt = dt_start_date
      while dt <= dt_end_date:
        if self.energa_api is not None and self.energa_api.is_ready() and dt not in energa_dates:
          logging.info("Getting data from Energa for %s", dt)
          energa_data = self._get_data_from_energa(dt)
          if energa_data is not None:
            add_data(source_name='energa', tenant_id=self.tenant_id, data=energa_data)
          else:
            return dt_start_date, dt-ONE_DAY, 'Energa:-1'

        if self.solaredge_api is not None and dt not in solaredge_dates:
          if se_calls_start is not None:
            se_calls_made = self.solaredge_api.calls_made - se_calls_start
          calls_needed = (
            self.solaredge_api.estimate_energy_15min_calls(dt)
            if hasattr(self.solaredge_api, 'estimate_energy_15min_calls')
            else len(quarter_hour_chunks(dt, dt, CONFIG.DATE_TIMEZONE))
          )
          if max_se_calls and (se_calls_made + calls_needed) > max_se_calls:
            logging.info("Reached SOLAREDGE_MAX_CALLS_PER_SYNC (%s) for tenant %s at %s (used=%s, next=%s); pacing remaining days to next sync",
                         max_se_calls, self.tenant_id, dt, se_calls_made, calls_needed)
            actual_end_date = dt - ONE_DAY
            break
          logging.info("Getting data from SolarEdge for %s (%s chunk calls)", dt, calls_needed)
          solaredge_data = self._get_data_from_solaredge(dt)
          if se_calls_start is not None:
            se_calls_made = self.solaredge_api.calls_made - se_calls_start
          else:
            se_calls_made += calls_needed
          if solaredge_data is not None:
            add_data(source_name='solaredge', tenant_id=self.tenant_id, data=solaredge_data)
          else:
            return dt_start_date, dt-ONE_DAY, 'SolarEdge:-1'

        dt += ONE_DAY

      logging.info('Syncing materialized tables')
      sync_status: tuple = check_sync_status(tenant_id=self.tenant_id)
      sync_calculations(self.tenant_id, recalculate=sync_status[3], recalculate_since=sync_status[4])

      return dt_start_date, actual_end_date, None

  @classmethod
  def trigger_background_worker(cls, app=None):
    """Spawns a detached background thread to run PVStatsSync.run_sync() if not already running."""
    if app is None:
      from flask import current_app
      app = current_app._get_current_object()

    def _worker():
      with app.app_context():
        try:
          cls.run_sync()
        except Exception as e:
          logging.exception("Background sync worker encountered an error: %s", e)

    thread = threading.Thread(target=_worker, name="pvstats-sync-worker", daemon=True)
    thread.start()
    return thread

  @classmethod
  @synchronous('schedule_lock')
  def schedule_syncs(cls, tenant_uuid:str=None, init:boolean=False) -> int:
    """Call this method to fill in the backlog of sync jobs to be executed.
    If tenant_uuid is not provided, sync for all tenant which were not refreshed today will be scheduled.

    Args:
        tenant_uuid (str, optional): Specify in case we want to request sync for a single tenant. Defaults to None.
        init (boolean, optional): Specify in case of request for single tenant only. Defaults to False.

    Returns:
        int: Number of sync added
    """
    from app.db import get_query_text
    from app.models import DB

    new_syncs = []

    if tenant_uuid is None:
      query_name = 'schedule_new_syncs'
      bind_arguments = {}
    else:
      query_name = 'schedule_new_sync_for_tenant'
      bind_arguments = {'tenant_uuid': tenant_uuid, 'initialize': init or False}
    # DB.session.begin()
    new_syncs = DB.session.execute(get_query_text(query_name), params=bind_arguments).fetchall()
    DB.session.commit()
    return len(new_syncs)

  @classmethod
  @synchronous('schedule_lock')
  def run_sync(cls) -> bool:
    from app.db import get_query_text
    from app.models import DB
    from app.models.task import SyncModel

    def __one_sync():
      next_sync_task = SyncModel.query.from_statement(get_query_text('select_next_sync_task')).one_or_none()

      if next_sync_task:
        from datetime import datetime

        from app.models.tenant import ProfileModel

        next_sync_task.start_at = datetime.now()
        next_sync_task.update_ts = func.now()
        DB.session.add(next_sync_task)
        DB.session.commit()
        tenant_profile = ProfileModel.query.filter_by(id=next_sync_task.tenant_id).one()

        if tenant_profile is not None:
          tenant_uuid = tenant_profile.tenant_uuid

          try:
            data_from, data_to, errors = PVStatsSync(tenant_uuid=tenant_uuid)\
                                                    .sync(initialize=next_sync_task.initialize)
            next_sync_task.data_from = data_from
            next_sync_task.data_to = data_to
            next_sync_task.errors = errors
          except Exception as e: # pylint: disable=broad-except
            logging.error("Problem running sync tenant UUID = %s; %s", tenant_uuid, e)
            next_sync_task.data_from = None
            next_sync_task.data_to = None
            next_sync_task.errors = f'sync issue: {str(e)[:200]} ...'

        else:
          next_sync_task.errors = f'Tenant with ID = {next_sync_task.tenant_id} not found'

        next_sync_task.finished_at = datetime.now()
        next_sync_task.update_ts = func.now()
        DB.session.add(next_sync_task)
        DB.session.commit()

        return True

      return False

    while __one_sync():
      import random
      from time import sleep
      sleep(random.randint(10, 60)) # sleep some time



  @classmethod
  def list_sync_errors(cls, tenant_id:int) -> set:
    from app.db import get_query_text
    from app.models import DB

    bind_arguments = {'tenant_id': tenant_id,}
    sync_errors = DB.session.execute(get_query_text('list_recent_sync_errors'), params=bind_arguments).fetchall()
    DB.session.commit()

    return { e[0] for e in sync_errors }

