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
"""Paiku Flask application factory."""
import logging
import os
from datetime import date, datetime
from typing import Union

from flask import Flask, jsonify, send_from_directory
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix


def _configure_logging(config_obj) -> None:
  """Configure root logging from the resolved Paiku configuration."""
  level_name = str(getattr(config_obj, 'LOGGING_LEVEL', 'INFO')).upper()
  level = getattr(logging, level_name, logging.INFO)
  log_file = getattr(config_obj, 'LOGGING_FILE', '')
  handlers = [logging.StreamHandler()]
  if log_file and log_file not in ('-', 'stdout', 'stderr'):
    try:
      log_dir = os.path.dirname(log_file)
      if log_dir:
        os.makedirs(log_dir, exist_ok=True)
      handlers.append(logging.FileHandler(log_file, mode='a', encoding='utf-8'))
    except OSError:
      # Read-only container filesystem: stream handler still captures logs for OTel/Docker.
      pass
  logging.basicConfig(
      format=getattr(config_obj, 'LOGGING_FORMAT', '%(asctime)s %(levelname)-8s %(name)-8s %(message)s'),
      datefmt=getattr(config_obj, 'LOGGING_DATEFMT', '%Y-%m-%d-%H:%M:%S'),
      level=level,
      handlers=handlers,
      force=False,
  )


def _register_blueprints(paiku_app: Flask) -> None:
  """Register all application blueprints."""
  from .cli import data
  paiku_app.register_blueprint(data.BP)

  from . import profile
  paiku_app.register_blueprint(profile.BP)

  from . import admin
  paiku_app.register_blueprint(admin.BP)

  from . import dashboard
  paiku_app.register_blueprint(dashboard.BP)

  from . import costs as costs_api
  paiku_app.register_blueprint(costs_api.BP)

  from . import charts as charts_api
  paiku_app.register_blueprint(charts_api.BP)

  from . import tasks
  paiku_app.register_blueprint(tasks.BP)


_ALLOWED_ERROR_PAGES = {401, 403, 404, 500}


def _register_routes_and_errors(paiku_app: Flask) -> None:
  """Register base routes, health endpoint, error handlers, and Jinja filters."""

  @paiku_app.route('/')
  def index_page():
    from app.fn import render
    return render(template='index.html', path='/', body_id='page-top')

  @paiku_app.route('/favicon.ico')
  def favicon_ico():
    return send_from_directory(
        os.path.join(paiku_app.root_path, 'static', 'img'),
        'paiku-logo-240-icon.png',
        mimetype='image/png',
    )

  @paiku_app.route('/terms-conditions')
  def terms_and_conditions():
    from app.fn import render
    return render(template='terms_and_conditions.html', body_id='terms-and-conditions')

  @paiku_app.route('/healthz')
  def healthz():
    from app.models import DB
    from version import VERSION
    db_status = 'ok'
    status_code = 200
    try:
      DB.session.execute(text('SELECT 1'))
    except Exception:  # pylint: disable=broad-except
      db_status = 'error'
      status_code = 503
    return jsonify({'status': 'ok' if status_code == 200 else 'degraded', 'version': VERSION, 'db': db_status}), status_code

  @paiku_app.route('/errors/<int:code>')
  def error_page_test(code: int):
    from flask import abort

    from app.fn import render
    if code not in _ALLOWED_ERROR_PAGES:
      abort(404)
    return render(f'errors/{code}.html'), code

  @paiku_app.errorhandler(401)
  def _auth_required(_e):
    from app.fn import render
    return render('errors/401.html'), 401

  @paiku_app.errorhandler(403)
  def _forbidden_page(_e):
    from app.fn import render
    return render('errors/403.html'), 403

  @paiku_app.errorhandler(404)
  def _missing_page(_e):
    from app.fn import render
    return render('errors/404.html'), 404

  @paiku_app.errorhandler(500)
  def _internal_error(_e):
    from app.fn import render
    return render('errors/500.html'), 500

  @paiku_app.template_filter()
  def paiku_format_date(value: date | datetime | str, fmt: str = 'yyyy-MM-dd') -> str:
    if value is None:
      return ''
    if isinstance(value, str):
      return value
    if fmt == 'full':
      fmt = "EEEE, d. MMMM y 'at' HH:mm"
    elif fmt == 'medium':
      fmt = 'EE dd.MM.y HH:mm'
    from babel.dates import format_date
    return format_date(value, fmt)

  @paiku_app.template_filter()
  def format_number(value, precision: int = 4) -> str:
    return f'{value:0.{precision}f}'

  @paiku_app.template_filter()
  def print_kWh(value: float) -> str:
    from app.fn import print_kWh as _print_kwh
    formatted = _print_kwh(value)
    awh_value = formatted.split(' ')
    if len(awh_value) < 2:
      return f'<span class="paiku-energy"><span class="paiku-value">{formatted}</span></span>'
    return f'<span class="paiku-energy"><span class="paiku-value">{awh_value[0]}</span><span class="paiku-si">{awh_value[1]}</span></span>'

  @paiku_app.template_filter()
  def print_currency(value, currency: str | None = None) -> str:
    from app.fn import print_currency as _print_currency
    return _print_currency(value, currency=currency)

  @paiku_app.template_filter()
  def abs_sign(value: float) -> str:
    return globals()['abs_sign'](value)

  @paiku_app.template_filter()
  def apexcharts_options(options: dict) -> str:
    from app.fn import apexcharts_options as _apexchart_options
    return _apexchart_options(options)


def create_app(test_config: dict | None = None, init_db: bool | None = None):
  """Create and configure the Paiku Flask application.

  Args:
      test_config: Optional mapping overriding resolved configuration (used by tests).
      init_db: If True, run ``DB.create_all()`` during startup. Defaults to False when
               ``test_config`` is supplied or when ``AUTO_CREATE_DB`` is False.

  Returns:
      Tuple of ``(Flask app, Mail extension)``.
  """
  from flask_bootstrap import Bootstrap5
  from flask_limiter import Limiter
  from flask_limiter.util import get_remote_address
  from flask_mail import Mail
  from flask_migrate import Migrate
  from flask_session import Session
  from flask_wtf.csrf import CSRFProtect

  from app.config import CONFIG
  from app.models import DB
  from app.models import costs as _costs_model  # noqa: F401
  from app.models import pv as _pv_model  # noqa: F401
  from app.models import service as _service_model  # noqa: F401
  from app.models import task as _task_model  # noqa: F401
  from app.models import tenant as _tenant_model  # noqa: F401
  from app.models.tenant import login

  _configure_logging(CONFIG)

  paiku_app = Flask(__name__, instance_relative_config=True, static_url_path='/static')
  paiku_app.config.from_object(CONFIG)
  if test_config is not None:
    paiku_app.config.from_mapping(test_config)

  try:
    os.makedirs(paiku_app.instance_path, exist_ok=True)
  except OSError:
    pass

  # Flask-Session 0.8+: filesystem sessions use cachelib FileSystemCache if requested.
  if paiku_app.config.get('SESSION_TYPE') == 'filesystem':
    session_dir = paiku_app.config.get('SESSION_FILE_DIR') or os.path.join(paiku_app.instance_path, 'flask_session')
    try:
      os.makedirs(session_dir, exist_ok=True)
    except OSError:
      pass
    paiku_app.config['SESSION_FILE_DIR'] = session_dir
    if 'SESSION_CACHELIB' not in paiku_app.config:
      from cachelib.file import FileSystemCache
      paiku_app.config['SESSION_TYPE'] = 'cachelib'
      paiku_app.config['SESSION_CACHELIB'] = FileSystemCache(cache_dir=session_dir, threshold=500)

  if paiku_app.config.get('SESSION_TYPE') != 'null':
    Session(paiku_app)

  Migrate(paiku_app, DB)
  Bootstrap5(paiku_app)

  csrf = CSRFProtect(paiku_app)
  paiku_app.extensions['csrf'] = csrf

  limiter = Limiter(
    key_func=get_remote_address,
    app=paiku_app,
    default_limits=[paiku_app.config.get('RATELIMIT_DEFAULT', '200 per hour')],
    enabled=bool(paiku_app.config.get('RATELIMIT_ENABLED', True)),
    storage_uri='memory://',
  )
  paiku_app.extensions['limiter'] = limiter

  mail = Mail(paiku_app)
  paiku_app.extensions['mail'] = mail

  login.init_app(paiku_app)
  login.login_view = 'profile.login'
  login.login_message = 'User needs to be logged in to view this page'
  login.login_message_category = 'warning'

  DB.init_app(paiku_app)

  should_create_db = init_db if init_db is not None else (test_config is None and bool(paiku_app.config.get('AUTO_CREATE_DB', False)))
  if should_create_db:
    with paiku_app.app_context():
      DB.create_all()

  _register_blueprints(paiku_app)
  _register_routes_and_errors(paiku_app)

  from app.observability import configure_observability
  configure_observability(paiku_app)

  # Configure ProxyFix only when trusted proxy hops > 0.
  hops = int(paiku_app.config.get('TRUSTED_PROXY_HOPS', 1))
  if hops > 0:
    paiku_app.wsgi_app = ProxyFix(paiku_app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)

  return paiku_app, mail


def abs_sign(value: float) -> str:
  """Return directional CSS marker for numeric comparison diffs."""
  return 'L' if value < 0 else 'M' if value > 0 else 'N'


# Backwards-compatible lazy module attributes so `from app import create_app`
# never triggers eager DB initialization or fails during tooling imports.
_LAZY_INSTANCE: tuple[Flask, object] | None = None


def __getattr__(name: str):
  global _LAZY_INSTANCE
  if name in ('APP', 'MAIL'):
    if _LAZY_INSTANCE is None:
      _LAZY_INSTANCE = create_app()
    return _LAZY_INSTANCE[0] if name == 'APP' else _LAZY_INSTANCE[1]
  raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
