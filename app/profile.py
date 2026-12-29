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
profile.py

Blueprint services related to user profile
"""
import logging

from flask import Blueprint, Response, current_app, flash, redirect, request, url_for
from flask_login import current_user, login_required, login_user
from sqlalchemy import func

from app.fn import render
from app.models import DB
from app.models.tenant import ProfileModel, UserModel

BP = Blueprint('profile', __name__, url_prefix='/profile')

@BP.route('/register', methods=['POST', 'GET'])
def register():
  """Service handling user registration."""
  if current_user.is_authenticated:
    return redirect(url_for('dashboard.index'))

  if request.method == 'POST':
    _email = (request.form.get('email') or '').strip()
    if not _check_auth_rate_limit('register', _email):
      flash('Nie udało się zarejestrować konta. Spróbuj ponownie za chwilę.', 'danger')
      return render('profile/register.html', skip_register_prompt=True), 429
    import uuid

    _email = (request.form.get('email') or '').strip()
    _login = (request.form.get('login') or '').strip()
    _password = request.form.get('password') or ''

    if UserModel.query.filter_by(email=_email).first() is not None:
      flash('Nie udało się zarejestrować konta. Sprawdź podane dane.', 'danger')
      return render('profile/register.html', skip_register_prompt=True)

    tenant = ProfileModel(tenant_uuid=str(uuid.uuid4()))
    DB.session.add(tenant)
    DB.session.commit()

    user = UserModel(email=_email, login=_login, tenant_id=tenant.id)
    user.set_password(_password)
    DB.session.add(user)
    DB.session.commit()

    user.send_confirmation_email()

    return redirect(url_for('profile.login'))

  return render('profile/register.html', skip_register_prompt=True)

@BP.route('/confirm/<token>')
def confirm_email(token):
  from app.fn import confirm_token

  try:
    email = confirm_token(token)
  except Exception: # pylint: disable=broad-except
    flash('Podany link aktywacyjny jest niepoprawny', 'danger')

  user = UserModel.query.filter_by(email=email).first_or_404()
  tenant = ProfileModel.query.filter_by(id=user.tenant_id).first_or_404()

  if tenant.active_since is not None and tenant.active_until is None:
    flash('Konto zostało już został wcześniej aktywowane. Zaloguj się.', 'success')

  elif tenant.active_since is not None and tenant.active_until is not None:
    flash('Konto jest nieaktywne', 'failure')
    return redirect('/')

  else:
    from datetime import datetime

    tenant.active_since = datetime.now()
    tenant.update_ts = func.now()

    DB.session.add(tenant)
    DB.session.commit()
    flash('Konto zostało potwierdzone. Dziękujemy. Zaloguj się.', 'success')

  return redirect(url_for('profile.login'))

def _check_auth_rate_limit(scope: str, account_key: str = '') -> bool:
  """Check per-IP and per-account rate limit using configured RATELIMIT_LOGIN.

  Returns True when the request is allowed, False when rate-limited.
  """
  limiter = current_app.extensions.get('limiter')
  if limiter is None or not limiter.enabled:
    return True
  from flask_limiter.util import get_remote_address
  from limits import parse
  limit_spec = str(current_app.config.get('RATELIMIT_LOGIN', '10 per minute'))
  item = parse(limit_spec)
  ip_key = f'{scope}:ip:{get_remote_address()}'
  if not limiter.limiter.hit(item, ip_key):
    return False
  if account_key:
    acct_key = f'{scope}:acct:{account_key.strip().lower()}'
    if not limiter.limiter.hit(item, acct_key):
      return False
  return True


@BP.route('/login', methods=['POST', 'GET'])
def login():
  """Service handling user login with rate limiting and non-enumerating errors."""
  from flask import session
  if current_user.is_authenticated:
    return redirect('/dashboard')

  if request.method == 'POST':
    _login = (request.form.get('login') or '').strip()
    if not _check_auth_rate_limit('login', _login):
      flash('Nieprawidłowe dane logowania lub zbyt wiele prób. Spróbuj ponownie za chwilę.', 'danger')
      return render('profile/login.html', demo_login=None, skip_register_prompt=False), 429

    _user = UserModel.query.filter_by(login=_login).first()
    if _user is not None and not _user.is_disabled and _user.check_password(request.form.get('password') or ''):
      login_user(_user)
      session['is_demo_tenant'] = ProfileModel.is_demo_tenant(tenant_id=_user.tenant_id)
      return redirect('/dashboard')

    flash('Nieprawidłowe dane logowania lub zbyt wiele prób. Spróbuj ponownie za chwilę.', 'danger')

  demo_login = None
  try:
    demo_login = UserModel.query.filter_by(tenant_id=ProfileModel.get_demo_tenant().id).first().login
  except AttributeError as e:
    logging.warning('There is no demo user present; %s', e)

  return render('profile/login.html',
                demo_login=demo_login,
                skip_register_prompt=False)


@BP.route('/demo-login', methods=['POST'])
def demo_login():
  """Sign in as the configured demo tenant using server-side credentials (no bypass)."""
  from flask import session
  if current_user.is_authenticated:
    return redirect('/dashboard')
  if not _check_auth_rate_limit('login', 'demo'):
    flash('Nieprawidłowe dane logowania lub zbyt wiele prób. Spróbuj ponownie za chwilę.', 'danger')
    return redirect(url_for('profile.login')), 429
  demo_tenant = ProfileModel.get_demo_tenant()
  demo_user = UserModel.query.filter_by(tenant_id=demo_tenant.id).first()
  demo_password = str(current_app.config.get('DEMO_PASSWORD', '') or '')
  if demo_user is not None and not demo_user.is_disabled and demo_password and demo_user.check_password(demo_password):
    login_user(demo_user)
    session['is_demo_tenant'] = True
    return redirect('/dashboard')
  flash('Konto demo nie jest dostępne.', 'warning')
  return redirect(url_for('profile.login'))

@BP.route('/logout')
def logout():
  """Log user out and clear cached demo flag."""
  from flask import session
  from flask_login import logout_user
  logout_user()
  session.pop('is_demo_tenant', None)
  return redirect('/')

@BP.route('/password/reset', methods=['POST', 'GET'])
def initiate_password_reset() -> Response | str:
  """Initiate password reset with rate limiting and non-enumerating response."""
  if request.method == 'POST':
    email = (request.form.get('email') or '').strip()
    if not _check_auth_rate_limit('reset', email):
      flash('Jeśli podany adres istnieje w systemie, wysłaliśmy instrukcję resetu hasła.', 'info')
      return redirect(url_for('profile.login')), 429

    user = UserModel.query.filter_by(email=email).first()
    if user:
      tenant = ProfileModel.query.filter_by(id=user.tenant_id).first()
      if tenant and not tenant.is_demo:
        user.init_password_reset()

    flash('Jeśli podany adres istnieje w systemie, wysłaliśmy instrukcję resetu hasła.', 'info')
    return redirect(url_for('profile.login'))

  return render('profile/initiate_password_reset.html', skip_register_prompt=False)

@BP.route('/password/reset/<token>', methods=['GET', 'POST'])
def complete_reset_password(token) -> Response | str:
  from datetime import datetime

  from app.models.tenant import PasswordResetTokenModel

  token_record = PasswordResetTokenModel.query.filter_by(token=token).first()

  if not token_record:
    flash('Niepoprawny token.', 'danger')
    return redirect(url_for('profile.initiate_password_reset'))

  if token_record.expiration_date < datetime.now():
    flash('Wygasły token.', 'danger')
    return redirect(url_for('profile.initiate_password_reset'))

  user = UserModel.query.filter_by(id=token_record.user_id).first()

  if not user:
    flash('Niepoprawny token.', 'danger')
    return redirect(url_for('profile.initiate_password_reset'))

  if request.method == 'POST':
    new_password = request.form.get('new_password')
    user.set_password(new_password)
    DB.session.delete(token_record)
    DB.session.commit()
    flash('Twoje hasło zostało zresetowane. Możesz się nim teraz zalogować.', 'success')
    return redirect(url_for('profile.login'))

  return render('profile/new_password.html', user=user)


@BP.route('/config', methods=['GET', 'POST'])
@login_required
def config() -> str:
  if request.method == 'POST':
    if ProfileModel.is_demo_tenant(tenant_id=current_user.tenant_id):
      logging.warning('Could not update config data; this is a demo tenant id = %s', current_user.tenant_id)
      flash('Nie można aktualizować danych tenanta demo', 'warning')

    else:
      _cur_login = request.form['cur_login']
      _user = UserModel.query.filter(DB.and_(UserModel.login==_cur_login, UserModel.tenant_id==current_user.tenant_id)).first()
      if _user is not None:
        _user.email = request.form['email']
        _user.login = request.form['login']
        _password = request.form['password']
        _user.set_password(_password)
        _user.update_ts = func.now()
        DB.session.add(_user)
        DB.session.commit()

        flash('Twoje dane zostały zaktualizowane', 'success')
      else:
        logging.warning('Could not update %s\'s data; user with given login does not exist', _cur_login)
        flash('Wystąpił problem w czasie aktualizacji twoich danych', 'warning')

  return render('profile/config.html',
                         skip_register_prompt=True)

def _service_solaredge_oauth() -> tuple[str, str, str, str]:
  """Return service-level SolarEdge OAuth settings from Flask config."""
  return (
    str(current_app.config.get('SOLAREDGE_CLIENT_ID', '') or ''),
    str(current_app.config.get('SOLAREDGE_CLIENT_SECRET', '') or ''),
    str(current_app.config.get('SOLAREDGE_TOKEN_URL', '') or ''),
    str(current_app.config.get('SOLAREDGE_AUTHORIZE_URL', '') or ''),
  )


@BP.route('/credentials', methods=['GET', 'POST'])
@login_required
def credentials() -> str:
  from app.models.service import EnergaModel, SolaredgeModel
  from app.sync import PVStatsSync

  tenant_id = current_user.tenant_id

  energa = EnergaModel.query.filter_by(tenant_id=tenant_id).first()
  solaredge = SolaredgeModel.query.filter_by(tenant_id=tenant_id).first()
  sync_errors = PVStatsSync.list_sync_errors(tenant_id=tenant_id)
  svc_client_id, svc_client_secret, _, _ = _service_solaredge_oauth()
  se_service_oauth_ready = bool(svc_client_id and svc_client_secret)

  if request.method == 'POST':
    if ProfileModel.is_demo_tenant(tenant_id=tenant_id):
      logging.warning('Could not update credentials; this is a demo tenant id = %s', tenant_id)
      flash('Nie można aktualizować danych logowania tenanta demo', 'warning')
    else:
      action = request.form.get('action', '')
      if action == 'disconnect_solaredge' and solaredge is not None:
        DB.session.delete(solaredge)
        DB.session.commit()
        solaredge = None
        flash('Odłączono konto SolarEdge', 'info')
      elif action == 'clear_energa' and energa is not None:
        DB.session.delete(energa)
        DB.session.commit()
        energa = None
        flash('Usunięto dane uwierzytelniające Energa-Operator', 'info')
      else:
        eo_login = (request.form.get('eo_login') or '').strip()
        eo_password = request.form.get('eo_password') or ''
        se_site_id = (request.form.get('se_site_id') or '').strip()
        se_fleet_api_key = (request.form.get('se_fleet_api_key') or '').strip()

        if eo_login:
          if energa is None and eo_password:
            energa = EnergaModel(tenant_id=tenant_id, login=eo_login)
            energa.password = eo_password
            energa.update_ts = func.now()
            DB.session.add(energa)
            DB.session.commit()
            flash('Dane uwierzytelniające do Energa-Operator zostały ustawione', 'success')
          elif energa is not None:
            energa.login = eo_login
            if eo_password:
              energa.password = eo_password
            energa.update_ts = func.now()
            DB.session.add(energa)
            DB.session.commit()
            flash('Dane uwierzytelniające do Energa-Operator zostały zaktualizowane', 'success')

        if se_site_id or se_fleet_api_key:
          if not se_site_id.isdigit():
            flash('Site ID SolarEdge musi być liczbą', 'danger')
          elif not se_fleet_api_key and (solaredge is None or solaredge.auth_mode not in ('fleet', 'api_key')):
            flash('Podaj klucz Fleet API SolarEdge', 'danger')
          else:
            if solaredge is None:
              solaredge = SolaredgeModel(tenant_id=tenant_id)
            solaredge.site_id = int(se_site_id)
            solaredge.auth_mode = 'fleet'
            if se_fleet_api_key:
              solaredge.api_key = se_fleet_api_key
            solaredge.access_token = None
            solaredge.refresh_token = None
            solaredge.token_expires_at = None
            solaredge.update_ts = func.now()
            DB.session.add(solaredge)
            DB.session.commit()
            flash('Klucz Fleet API SolarEdge został zapisany', 'success')

  # Never decrypt or render stored secrets into HTML value attributes.
  eo_login = energa.login if energa else ''
  eo_has_password = bool(energa and energa._password)
  se_site_id = solaredge.site_id if solaredge else ''
  se_auth_mode = solaredge.auth_mode if solaredge else ''
  se_legacy = se_auth_mode == 'v1_legacy'
  se_oauth_connected = bool(solaredge and se_auth_mode == 'oauth' and solaredge._refresh_token)
  se_fleet_connected = bool(solaredge and se_auth_mode in ('fleet', 'api_key') and solaredge._api_key)
  se_configured = se_oauth_connected or se_fleet_connected

  tenant_uuid = ProfileModel.get_tenant_uuid(tenant_id)

  return render('profile/service_creds.html',
                eo_login=eo_login,
                eo_has_password=eo_has_password,
                se_site_id=se_site_id,
                se_auth_mode=se_auth_mode,
                se_legacy=se_legacy,
                se_oauth_connected=se_oauth_connected,
                se_fleet_connected=se_fleet_connected,
                se_configured=se_configured,
                se_service_oauth_ready=se_service_oauth_ready,
                tenant_uuid=tenant_uuid,
                sync_errors=sync_errors,
                skip_register_prompt=True)


@BP.route('/solaredge/authorize')
@login_required
def solaredge_authorize():
  """Redirect the user to SolarEdge Connect using the service-level OAuth app."""
  import secrets

  from flask import session

  from app.ingest.solaredge import DEFAULT_AUTHORIZE_URL, build_authorize_url

  if ProfileModel.is_demo_tenant(tenant_id=current_user.tenant_id):
    flash('Nie można łączyć konta SolarEdge dla tenanta demo', 'warning')
    return redirect(url_for('profile.credentials'))

  svc_client_id, svc_client_secret, _, authorize_url = _service_solaredge_oauth()
  if not (svc_client_id and svc_client_secret):
    flash('Aplikacja OAuth SolarEdge nie jest skonfigurowana przez operatora instancji', 'warning')
    return redirect(url_for('profile.credentials'))

  # SolarEdge Connect echoes `external_id` back instead of `state`; use it as the CSRF nonce.
  nonce = secrets.token_urlsafe(32)
  session['solaredge_oauth_state'] = nonce
  return redirect(build_authorize_url(svc_client_id, nonce, authorize_url or DEFAULT_AUTHORIZE_URL))


@BP.route('/solaredge/callback')
@login_required
def solaredge_callback():
  """Validate `external_id` nonce, exchange authorization code with service creds, and persist tokens."""
  import hmac

  from flask import session

  from app.ingest.solaredge import DEFAULT_TOKEN_URL, SolarEdgeError, exchange_code
  from app.models.service import SolaredgeModel

  expected = session.pop('solaredge_oauth_state', None)
  received = request.args.get('external_id', '')
  if not expected or not hmac.compare_digest(expected, received):
    logging.warning('SolarEdge OAuth callback with invalid external_id for tenant ID = %s', current_user.tenant_id)
    flash('Nieprawidłowa odpowiedź autoryzacji SolarEdge', 'danger')
    return redirect(url_for('profile.credentials'))

  code = request.args.get('code')
  site_id = request.args.get('site_id', '')
  if request.args.get('error') or not code or not site_id.isdigit():
    flash('Autoryzacja SolarEdge nie powiodła się', 'danger')
    return redirect(url_for('profile.credentials'))

  svc_client_id, svc_client_secret, token_url, _ = _service_solaredge_oauth()
  solaredge = SolaredgeModel.query.filter_by(tenant_id=current_user.tenant_id).first()
  if solaredge is None:
    solaredge = SolaredgeModel(tenant_id=current_user.tenant_id)

  try:
    exchange_code(
      solaredge,
      code,
      client_id=svc_client_id,
      client_secret=svc_client_secret,
      token_url=token_url or DEFAULT_TOKEN_URL,
    )
  except SolarEdgeError as e:
    logging.warning('SolarEdge code exchange failed for tenant ID = %s; %s', current_user.tenant_id, e)
    flash('Nie udało się połączyć z SolarEdge', 'danger')
    return redirect(url_for('profile.credentials'))

  solaredge.auth_mode = 'oauth'
  solaredge.site_id = int(site_id)
  solaredge.api_key = None
  solaredge.update_ts = func.now()
  DB.session.add(solaredge)
  DB.session.commit()
  flash('Połączono z SolarEdge', 'success')
  return redirect(url_for('profile.credentials'))

@BP.route('/power', methods=['GET', 'POST'])
@login_required
def power():
  from app.models.tenant import PowerModel

  tenant_id = current_user.tenant_id

  _power = PowerModel.query\
                     .filter_by(tenant_id=tenant_id)\
                     .filter_by(valid_to=None)\
                     .first()

  if request.method == 'POST':

    if ProfileModel.is_demo_tenant(tenant_id=tenant_id):
      logging.warning('Could not update power information; this is a demo tenant id = %s', tenant_id)
      flash('Nie można aktualizować danych tenanta demo', 'warning')

    else:
      from datetime import datetime

      peak_value = float(request.form.get('peak_value', 0.0))
      vstorage_coef = 0.8 if float(peak_value) < 10.0 else 0.7

      if _power is not None and _power.peak_value != peak_value:
          _power.valid_to = datetime.now()
          _power.update_ts = func.now()
          DB.session.add(_power)

      if _power is None or _power.peak_value != peak_value:
          _power = PowerModel(tenant_id=tenant_id,
                            peak_value=peak_value,
                            vstorage_coef=vstorage_coef,
                            valid_from=datetime.now())
          DB.session.add(_power)

      DB.session.commit()

      flash('Parametry instalacji zostały ustawione', 'success')

  return render('profile/power.html',
                power=_power)
