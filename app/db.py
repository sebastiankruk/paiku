#!/usr/bin/env python3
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
db.py

Wrapper for DB operations
"""
import logging
from datetime import date

from sqlalchemy.engine.result import ResultMetaData

from app.models.tenant import ProfileModel


def is_valid_source_name(source_name:str) -> bool:
  """Checks whether given name is a proper name of a energy source
  """
  return source_name in ('energa', 'solaredge')

def add_data(source_name, tenant_id, data):
  """Inserts data into source table

  Args:
      source_name (str): Name of the energy stats source
      tenant_id: ID of the tenant
      data (list): of dicts to be added to DB
  """
  from sqlalchemy import text

  from app.models import DB

  if data is None or len(data) < 1 or not is_valid_source_name(source_name):
    return

  col_names = ', '.join([*data[0].keys(), 'tenant_id'])
  col_values = ', '.join([f':{k}' for k in data[0].keys()] + [':tenant_id'])
  query = text(f"INSERT INTO pv.{source_name} ({col_names}) VALUES ({col_values}) ON CONFLICT DO NOTHING") # nosec B608

  tenant_data = [{**rdata, 'tenant_id': tenant_id} for rdata in data]

  with DB.engine.connect() as connection:
    with connection.begin() as transaction:
      try:
        connection.execute(query, tenant_data)
      except Exception as error: # pylint: disable=broad-except
        logging.error("Problem bulk-loading data into %s\n%s", source_name, error)
        transaction.rollback()
      else:
        transaction.commit()

def get_last_full_day(tenant_id) -> date:
  """Fetches last full day with data available from Energa and SolarEdge

  Args:
      tenant_id: ID of the tenant

  Returns:
      datetime: day with full data
  """
  query = "SELECT * FROM pv.f_full_last_day(:tenant_id)"
  bind_arguments = {'tenant_id': tenant_id}

  (last_full_day) = execute_query(query, params=bind_arguments, fname='fetchone')

  return last_full_day[0]

def list_full_days(since_day, source, tenant_id) -> list:
  """Returns days with full data since given time

  Args:
      since_day (str): analyze data from given day
      source (str): name of the source to use
      tenant_id: ID of the tenant

  Returns:
      list: of str of dates
  """
  if is_valid_source_name(source):
    query: str = f"SELECT day FROM pv.v_{source}_dates WHERE day >= CAST(:since_day AS date) AND tenant_id = :tenant_id"  # nosec B608
    bind_arguments = {
      'since_day': since_day,
      'tenant_id': tenant_id
    }
    full_days: list = [ d[0] for d in execute_query(query, params=bind_arguments, fname='fetchall') ]

    return full_days

  return []

def check_sync_status(tenant_id:int)->tuple:
  """Wraps SQL that checkes the synchronizetion of calculcations into a Python call

  Returns:
      Tuple: ( tenant_id INTEGER,
          needs_bill_prior_april22 BOOL,
          incorrect_bill_dates BOOL,
          needs_storage_sync BOOL,
          sync_start_time TIMESTAMP )
  """
  from sqlalchemy import func
  logging.debug("Checking calculations synchronization status for tenant = %s", tenant_id)
  return execute_query('SELECT * FROM pv.f_check_sync(:tenant_id)',
                       fname=('fetchall' if tenant_id is None else 'fetchone'),
                       params={'tenant_id': tenant_id}) or (tenant_id, False, False, func.now())

def sync_calculations(tenant_id:int=None, recalculate:bool=False, recalculate_since=None) -> None:
  """Synchronizes calculations for all or given tenant, with possible recalculations from begining or since given date
  """

  def __delete(_model, _tenant_id:int) -> None:
    """Delete whole or some dat for given tenant
    """
    logging.debug("Resetting calculations to day = %s", recalculate_since)
    _qf = _model.query.filter_by(tenant_id=_tenant_id)
    if recalculate_since is not None:
      _qf = _qf.filter(_model.hour>=recalculate_since)
    _qf.delete(synchronize_session=False)

  def __sync_calculations_for_tenant(_tenant_id:int) -> None:
    """Synchronizes calculations in pv.energa_storage and pv.energy

    Args:
        tenant_id (int): ID of the tenant
    """
    if recalculate:
      from app.models import DB
      from app.models.pv import EnergaStorageModel, EnergyModel

      logging.debug(f'Will reset energa {"" if recalculate_since is None else "(since %s)"} storage and energy calculations for tenant = %s', recalculate_since, _tenant_id)

      __delete(EnergaStorageModel, _tenant_id)
      __delete(EnergyModel, _tenant_id)
      DB.session.commit()

    sync_energa_storage(_tenant_id)
    sync_energy(_tenant_id)
    sync_energy_storage_daily(_tenant_id)
    sync_energy_age(_tenant_id)

  if tenant_id is None:
    logging.debug('Updating energa storage and energy for all tenants')
    from app.models import DB

    for tenant in ProfileModel.query.filter(DB.and_(ProfileModel.active_since.isnot(None), ProfileModel.active_until.is_(None))).all():
      __sync_calculations_for_tenant(tenant.id)
  else:
    __sync_calculations_for_tenant(tenant_id)

def sync_energa_storage(tenant_id:int) -> None:
  """Updates pv.energa_storage based on calculated values in pv.f_energa_storage."""
  from flask import current_app
  deposit_coef = float(current_app.config['SAVINGS_DEPOSIT_COEF'])
  logging.info("Syncing pv.energa_storage for tenant = %s", tenant_id)
  execute_query(
    get_query_text('sync_energa_storage'),
    fname=None,
    params={'tenant_id': tenant_id, 'deposit_coef': deposit_coef},
  )
  logging.info("Done syncing pv.energa_storage for tenant = %s", tenant_id)

def sync_energy(tenant_id:int) -> None:
  """Updates pv.energy based on calculated values in pv.f_energy."""
  from flask import current_app
  deposit_coef = float(current_app.config['SAVINGS_DEPOSIT_COEF'])
  logging.info("Syncing pv.energy for tenant = %s", tenant_id)
  execute_query(
    get_query_text('sync_energy'),
    fname=None,
    params={'tenant_id': tenant_id, 'deposit_coef': deposit_coef},
  )
  logging.info("Done syncing pv.energy for tenant = %s", tenant_id)

def sync_energy_storage_daily(tenant_id:int) -> None:
  """Updates pv.energy_storage_daily with daily aggregates from pv.energy
  """
  from datetime import date, timedelta

  logging.info("Syncing pv.energy_storage_daily for tenant = %s", tenant_id)

  # Get the date range to sync - last 30 days to handle late data updates
  end_date = date.today() - timedelta(days=1)  # Yesterday
  start_date = end_date - timedelta(days=30)   # Last 30 days

  # Sync each day
  current_date = start_date
  while current_date <= end_date:
    execute_query(
      "SELECT pv.f_sync_energy_storage_daily(:tenant_id, :sync_date)",
      fname=None,
      params={'tenant_id': tenant_id, 'sync_date': current_date}
    )
    current_date += timedelta(days=1)

  logging.info("Done syncing pv.energy_storage_daily for tenant = %s", tenant_id)

def sync_energy_age(tenant_id:int) -> None:
  """Calculates and caches energy age for the most recent date
  """
  from datetime import date, timedelta

  logging.info("Calculating energy age for tenant = %s", tenant_id)

  # Calculate for yesterday (today's data might not be complete)
  calc_date = date.today() - timedelta(days=1)

  # Calculate energy age using the incremental function
  result = execute_query(
    "SELECT * FROM pv.f_calculate_energy_age_incremental(:tenant_id, :calc_date)",
    fname='fetchall',
    params={'tenant_id': tenant_id, 'calc_date': calc_date}
  )

  if result:
    row = result[0]
    ts_first_wh = row[0]
    in_storage = row[1]

    if ts_first_wh is not None:
      # Cache the result in pv.energy_age
      execute_query(
        """INSERT INTO pv.energy_age (selected_date, tenant_id, in_storage, ts_first_wh)
           VALUES (:calc_date, :tenant_id, :in_storage, :ts_first_wh)
           ON CONFLICT (selected_date, tenant_id)
           DO UPDATE SET
             in_storage = EXCLUDED.in_storage,
             ts_first_wh = EXCLUDED.ts_first_wh,
             create_ts = NOW()""",
        fname=None,
        params={
          'calc_date': calc_date,
          'tenant_id': tenant_id,
          'in_storage': in_storage,
          'ts_first_wh': ts_first_wh
        }
      )

      logging.info("Cached energy age for tenant = %s: in_storage=%s, ts_first_wh=%s",
                   tenant_id, in_storage, ts_first_wh)
    else:
      logging.info("No energy in storage for tenant = %s on %s (ts_first_wh is null)", tenant_id, calc_date)
  else:
    logging.warning("No energy age calculated for tenant = %s on %s", tenant_id, calc_date)

def reset_data_since(day_next_after_last_full_day, tenant_id) -> None:
  """Ensures data in all tables is cleared after last full day - can come handy - should be executed before calling list_full_days
  """
  logging.warning("Resetting all data since %s for tenant = %s", day_next_after_last_full_day, tenant_id)
  execute_query(get_query_text('reset_data'),
                fname=None,
                params={
                    'tenant_id': tenant_id,
                    'day_next_after_last_full_day': day_next_after_last_full_day
                })


###########################
#   DB helper functions   #
###########################

__queries_cache = {}

def get_query_text(query_name):
    """Returns an SQL query in a form of a query string. If possible it retrieves it from cache

    Args:
        query_name (str): query name (without .sql)
    """
    from sqlalchemy import text

    if query_name not in __queries_cache:
      from flask import current_app
      try:
        with current_app.open_resource(f'./resources/sql/{query_name}.sql') as f:
          query_text = f.read().decode('utf-8')
      except RuntimeError:
        with open(f'./app/resources/sql/{query_name}.sql', encoding='utf-8') as f:
          query_text = f.read()

      __queries_cache[query_name] = text(query_text)
    return __queries_cache[query_name]

def execute_query(query, params=None, fname='fetchall'):
  """Execute given query (by name stored in app/resources/sql/) with SQL Alchemy

  Args:
      query (str): query name - to be resolved into file name app/resources/sql/{query}.sql

  Returns:
      _type_: Results
  """
  from sqlalchemy import text

  from app.models import DB

  results = None
  stmt = text(query) if isinstance(query, str) else query
  resultset = DB.session.execute(stmt, params=params or {})
  if fname is not None and resultset.returns_rows:
    results = getattr(resultset, fname)()
  DB.session.commit()

  return results

def result_columns(results: ResultMetaData) -> list:
  # Fetch all rows
  rows = results.fetchall()

  columns = list(results.keys())
  results = [
    [[row[0], row[columns.index(col)]] for row in rows]
    for col in columns[1:]
  ]
  return results

def read_data(query_path: str, tenant_id: int, period_start: str, period_end: str) -> list:
  """Reads data based on given query

  Args:
      query_path (str): path to the query
      tenant_id (int): id of tenant
      period_start (str): start of period to read data
      period_end (str): end of period to read data

  Returns:
      List: of list per each row
  """
  from app.models import DB
  bind_arguments = {
      'tenant_id': tenant_id,
      'period_start': period_start,
      'period_end': period_end,
  }
  data_results = DB.session.execute(get_query_text(query_path), params=bind_arguments)
  data = result_columns(data_results)
  DB.session.commit()
  return data
