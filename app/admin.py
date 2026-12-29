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
admin.py

Section with operations restricted to admin users only
"""
import logging

from flask import Blueprint, abort, flash, redirect, request, session, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.db import get_query_text
from app.fn import render
from app.models import DB
from app.models.tenant import ProfileModel, UserModel

BP = Blueprint('admin', __name__, url_prefix='/admin')

@BP.route('', methods=['GET'])
@login_required
def index():

  if current_user.is_authenticated and current_user.is_admin:
    _tenants = DB.session.execute(get_query_text('admin/list_tenants_and_stats')).fetchall()
    DB.session.commit()

    return render('admin/index.html',
                  tenants=_tenants)
  else:
    abort(403)

@BP.route('/tenants/<int:tenant_id>', methods=['GET'])
@login_required
def tenant(tenant_id: int = None):

  if current_user.is_authenticated and current_user.is_admin:

    range_begin = request.args.get('dp-start', session.get('dp-start', ''))
    range_end = request.args.get('dp-end', session.get('dp-end', ''))
    range_label = request.args.get('dp-label', session.get('dp-label', ''))

    bind_arguments = {
      'tenant_id': tenant_id,
      'range_begin': range_begin,
      'range_end': range_end
    }

    _tenant_stats  = DB.session.execute(get_query_text('admin/get_tenant_data_stats'), params=bind_arguments).fetchone()
    _tasks_history = DB.session.execute(get_query_text('admin/list_tasks_status'),     params=bind_arguments).fetchall()
    # DB.session.commit()

    session['dp-start'] = range_begin
    session['dp-end'] = range_end
    session['dp-label'] = range_label

    return render('admin/tenant.html',
                  tenant=_tenant_stats,
                  tasks=_tasks_history,
                  range_begin=range_begin,
                  range_end=range_end,
                  range_label=range_label,
                  tenant_id=tenant_id)
  abort(403)

@BP.route('/tenants/<int:tenant_id>/actions/<action>', methods=['POST'])
@login_required
def tenant_action(tenant_id: int, action: str = None):
  if current_user.is_authenticated and current_user.is_admin:
    from datetime import datetime

    from app.sync import PVStatsSync

    _tenant = ProfileModel.query.filter_by(id=tenant_id).first_or_404()
    tenant_uuid = _tenant.tenant_uuid

    if action == 'sync':
      PVStatsSync.schedule_syncs(tenant_uuid=tenant_uuid, init=False)
      PVStatsSync.trigger_background_worker()
      logging.debug("Scheduled sync for tenant %s", tenant_uuid)
      flash(f'Zlecono aktualizację danych dla {tenant_uuid}', 'success')
    elif action == 'analyze':
      #TODO implement
      flash(f'Ponowne przeanalizowanie danych dla {tenant_id} - NIE zostało zaimplementowane', 'warning')
    elif action == 'resync':
      PVStatsSync.schedule_syncs(tenant_uuid=tenant_uuid, init=True)
      PVStatsSync.trigger_background_worker()
      logging.debug("Scheduled resync for tenant %s", tenant_uuid)
      flash(f'Zlecono ponowną synchronizację danych dla {tenant_uuid}', 'success')
    elif action == 'disable':
      _tenant.active_until = datetime.now()
      _tenant.update_ts = func.now()
      DB.session.add(_tenant)
      DB.session.commit()
      flash(f'Tenant {tenant_uuid} został wyłączony', 'success')
    elif action == 'enable':
      _tenant.active_until = None
      _tenant.update_ts = func.now()
      DB.session.add(_tenant)
      DB.session.commit()
      flash(f'Tenant {tenant_uuid} został włączony', 'success')
    elif action == 'delete':
      #TODO implement
      flash(f'Tenant {tenant_uuid} został NIE usunięty', 'warning')
    else:
      flash(f'Akcja {action} nie została rozpoznana', 'danger')

    return redirect(url_for('admin.tenant', tenant_id=tenant_id))

  abort(403)

@BP.route('/tenants/<int:tenant_id>/users', methods=['GET'])
@login_required
def users(tenant_id: int = None):

  if current_user.is_authenticated and current_user.is_admin:
    bind_arguments = {
      'tenant_id': tenant_id
    }

    _tenant_stats = DB.session.execute(get_query_text('admin/get_tenant_data_stats'), params=bind_arguments).fetchone()
    _tenant_users = DB.session.execute(get_query_text('admin/list_tenant_users'), params=bind_arguments).fetchall()

    return render('admin/users.html',
                  tenant=_tenant_stats,
                  users=_tenant_users,
                  tenant_id=tenant_id)
  else:
    abort(403)


@BP.route('/tenant/<int:tenant_id>/users/action/<action>', methods=['POST'])
@BP.route('/tenant/<int:tenant_id>/users/<user_login>/action/<action>', methods=['POST'])
@login_required
def user_action(tenant_id: int, action: str, user_login:str = None):

  if current_user.is_authenticated and current_user.is_admin:
    _user = UserModel.query.filter_by(tenant_id=tenant_id, login=user_login).first_or_404() \
            if user_login is not None else \
            None

    if _user is None:
      _all_tenant_users = UserModel.query.filter_by(tenant_id=tenant_id)
      # actions for all users
      if action == 'activate':
        logging.debug("Activating all users in tenant %s", tenant_id)
        _all_tenant_users.update({'is_disabled': False})
        flash('Aktywowano wszystkich użytkowników', 'success')

      elif action == 'deactivate':
        logging.debug("De-activating users in tenant %s", tenant_id)
        _all_tenant_users.update({'is_disabled': True})
        flash('Deaktywowano wszystkich użytkowników', 'success')

      elif action == 'password-reset':
        _t = ProfileModel.query.filter_by(id=tenant_id).first()
        if _t.is_demo:
          logging.debug("Cannot reset password for tenant %s that is a demo", tenant_id)
          flash('Nie można zresetować haseł użytkowników demo', 'warning')
        else:
          for _tenant_user in _all_tenant_users.all():
            _tenant_user.init_password_reset()
          logging.debug("Password for all users in tenant %s has been reset", tenant_id)
          flash('Zresetowano hasło dla wszystkich użytkowników', 'success')

      elif action == 'add-new-user' and request.method == 'POST':
        _email = request.form['email']
        _login = request.form['login']

        if UserModel.query.filter(DB.or_(UserModel.email==_email,
                                         UserModel.login==_login)).first() is None:

          new_user = UserModel(email=_email, login=_login, tenant_id=tenant_id)
          DB.session.add(new_user)
          DB.session.commit()

          new_user.init_new_user()

          logging.debug("New user %s/%s added to tenant %s", _login, _email, tenant_id)
          flash('Dodano użytkownika', 'success')
        else:
          logging.debug("Could not add user %s/%s as it already exists", _login, _email)
          flash(f'Email {_email} / login {_login} już istnieje', 'warning')


    else:
      # actions for selected user
      if action == 'activate':
        logging.debug("Activating user %s @ %s", user_login, tenant_id)
        _user.is_disabled = False
        flash(f'Aktywowano użytkownika {user_login}', 'success')

      elif action == 'deactivate':
        logging.debug("De-activating user %s @ %s", user_login, tenant_id)
        _user.is_disabled = True
        flash(f'Deaktywowano użytkownika {user_login}', 'success')

      elif action == 'password-reset':
        _t = ProfileModel.query.filter_by(id = tenant_id).first()
        if _t.is_demo:
          logging.debug("Cannot reset password for tenant %s that is a demo", tenant_id)
          flash('Nie można zresetować haseł użytkowników demo', 'warning')
        else:
          _user.init_password_reset()
          logging.debug("Reseting password for user %s @ %s", user_login, tenant_id)
          flash(f'Zresetowano hasło dla użytkownika {user_login}', 'success')

      _user.update_ts = func.now()
      DB.session.add(_user)
      DB.session.commit()


    bind_arguments = {
      'tenant_id': tenant_id
    }

    logging.debug(bind_arguments)

    _tenant_stats = DB.session.execute(get_query_text('admin/get_tenant_data_stats'), params=bind_arguments).fetchone()
    _tenant_users = DB.session.execute(get_query_text('admin/list_tenant_users'), params=bind_arguments).fetchall()

    return render('admin/users.html',
                  tenant=_tenant_stats,
                  users=_tenant_users,
                  tenant_id=tenant_id)
  else:
    abort(403)
