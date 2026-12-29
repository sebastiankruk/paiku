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
# defins functions used to manage demo tenant
from datetime import date

from app.models.tenant import ProfileModel, UserModel


def create_demo_tenant() -> ProfileModel:
  """Creates DEMO user

  The login, email and password come from `CONFIG` rather than from literals here. They
  used to be written in this function, and a password in source is a password that cannot
  be changed without a commit.

  Read this before treating them as protection: `UserModel.check_password` returns True
  for ANY password on a demo tenant (app/models/tenant.py), so the stored hash is never
  compared and none of the three restricts access to anything. `security-hardening` closes
  that. Until it does, do not put a real credential in PAIKU_DEMO_PASSWORD -- there is
  nothing there to protect, and a value that looks load-bearing invites someone to rely
  on it.
  """
  import uuid
  from datetime import datetime

  from sqlalchemy import func

  from app.config import CONFIG
  from app.models import DB

  tenant = ProfileModel(tenant_uuid=str(uuid.uuid4()))
  tenant.is_demo = True
  tenant.active_since = datetime.now()
  tenant.update_ts = func.now()
  DB.session.add(tenant)
  DB.session.commit()

  user = UserModel(
      email=CONFIG.DEMO_EMAIL,
      login=CONFIG.DEMO_LOGIN,
      tenant_id=tenant.id,
  )
  user.set_password(CONFIG.DEMO_PASSWORD)
  DB.session.add(user)
  DB.session.commit()

  return tenant


def sync_data(tenant:ProfileModel=None, initialize:bool=False) -> tuple[date, date, str]:
  """Synchronize demo data to given tenant

  Args:
      tenant (ProfileModel): Demo tenant to fill in with "randomized" data
      initialize (bool): Should we re-initialize demo tenant

  Returns:
    tuple[date, date, Literal]: Status tuple (sync period start date, end date, error description)
  """
  import logging

  from app.db import execute_query, get_query_text, sync_calculations

  demo_tenant = tenant or ProfileModel.get_demo_tenant()
  tenant_id = demo_tenant.id

  logging.info("Generating data for demo tenant = %s (initialize = %s)", tenant_id, initialize)
  execute_query('SELECT * FROM pv.f_generate_demo(:tenant_id, :initialize)',
                fname=None,
                params={
                    'tenant_id' : tenant_id,
                    'initialize': initialize
                })

  (min_ts, max_ts) = execute_query(get_query_text('demo/get_update_date_ranges'),
                                   fname='fetchone',
                                   params={
                                      'tenant_id' : tenant_id
                                   })

  sync_calculations(tenant_id, initialize, min_ts)

  return (min_ts, max_ts, None)
