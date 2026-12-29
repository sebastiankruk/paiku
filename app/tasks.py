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
tasks.py

Blueprint services related to scheduling background tasks.
"""
from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user, login_required

BP = Blueprint('tasks', __name__, url_prefix='/tasks')


@BP.route('/schedule_sync/<tenant_uuid>', methods=['POST'])
@login_required
def schedule_sync(tenant_uuid: str):
  """Schedule a background sync exclusively for the caller's own tenant (or admin)."""
  from app.models.tenant import ProfileModel
  from app.sync import PVStatsSync

  target_tenant = ProfileModel.query.filter_by(tenant_uuid=tenant_uuid).first()
  if target_tenant is None:
    abort(404)
  if target_tenant.id != current_user.tenant_id and not getattr(current_user, 'is_admin', False):
    abort(404)

  init_flag = str(request.form.get('init', request.args.get('init', ''))).lower() in ('1', 'true', 'yes', 'on')
  scheduled_sync = PVStatsSync.schedule_syncs(tenant_uuid=tenant_uuid, init=init_flag)
  was_scheduled = scheduled_sync > 0
  if was_scheduled:
    PVStatsSync.trigger_background_worker()

  flash(
    f'Synchronizacja danych {"" if was_scheduled else "nie "}została zaplanowana.',
    'primary' if was_scheduled else 'warning',
  )
  return redirect(url_for('dashboard.index'))
