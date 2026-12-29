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
"""Shared real-PostgreSQL fixtures for Paiku pytest suite.

Uses ``PAIKU_TEST_DB_URL`` when provided; otherwise spins up an ephemeral local Docker
``postgres:18-alpine`` container on port ``5436`` (never touching dev/prod databases).
"""
import os
import secrets
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import psycopg
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
  sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / 'cli') not in sys.path:
  sys.path.append(str(REPO_ROOT / 'cli'))

TEST_CONTAINER = 'paiku-pytest-pg'
TEST_PORT = int(os.environ.get('PAIKU_TEST_PG_PORT', '5436'))
TEST_DB_NAME = 'paiku_test_suite'
TEST_DB_USER = 'paiku_test'
TEST_DB_PASS = 'paiku_test_scratch_pw_1234'

# Provide safe scratch defaults at import/collection time so modules importing
# ``app.config`` (e.g. ``tests/test_config.py``) can be collected without a `.env` file.
os.environ.setdefault('PAIKU_SECRET_KEY', secrets.token_hex(32))
os.environ.setdefault('PAIKU_SECURITY_PASSWORD_SALT', secrets.token_hex(32))
os.environ.setdefault(
  'PAIKU_DB_URL',
  f'postgresql://{TEST_DB_USER}:{TEST_DB_PASS}@127.0.0.1:{TEST_PORT}/{TEST_DB_NAME}',
)
os.environ.setdefault('PAIKU_POSTGRES_PASSWORD', TEST_DB_PASS)
os.environ.setdefault('OTEL_TRACES_EXPORTER', 'none')
os.environ.setdefault('LOGGING_FILE', '-')


def _wait_pg(url: str, timeout: float = 30.0) -> None:
  deadline = time.time() + timeout
  while True:
    try:
      with psycopg.connect(url, connect_timeout=2) as conn:
        with conn.cursor() as cur:
          cur.execute('SELECT 1')
      return
    except Exception:
      if time.time() >= deadline:
        raise
      time.sleep(0.5)


@pytest.fixture(scope='session')
def pg_db_url():
  """Provide a real PostgreSQL scratch database URL for the test session."""
  env_url = os.environ.get('PAIKU_TEST_DB_URL', '').strip()
  if env_url:
    if 'test' not in env_url.lower():
      pytest.fail(f'PAIKU_TEST_DB_URL must point at a scratch database containing "test": {env_url}')
    yield env_url
    return

  if not shutil.which('docker'):
    pytest.skip('Neither PAIKU_TEST_DB_URL nor docker is available for PostgreSQL tests.')

  subprocess.run(['docker', 'rm', '-f', TEST_CONTAINER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
  subprocess.run(
    [
      'docker', 'run', '-d', '--rm', '--name', TEST_CONTAINER,
      '-e', f'POSTGRES_USER={TEST_DB_USER}',
      '-e', f'POSTGRES_PASSWORD={TEST_DB_PASS}',
      '-e', f'POSTGRES_DB={TEST_DB_NAME}',
      '-p', f'127.0.0.1:{TEST_PORT}:5432',
      'postgres:18-alpine',
    ],
    check=True,
    stdout=subprocess.DEVNULL,
  )
  url = f'postgresql://{TEST_DB_USER}:{TEST_DB_PASS}@127.0.0.1:{TEST_PORT}/{TEST_DB_NAME}'
  try:
    _wait_pg(url)
    yield url
  finally:
    subprocess.run(['docker', 'rm', '-f', TEST_CONTAINER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


@pytest.fixture(scope='session')
def flask_app(pg_db_url):
  """Create the Flask app backed by the migrated real PostgreSQL database."""
  pw_part = pg_db_url.split('://', 1)[1].split('@', 1)[0].split(':', 1)[1] if '@' in pg_db_url and ':' in pg_db_url.split('@', 1)[0] else TEST_DB_PASS
  os.environ['PAIKU_SECRET_KEY'] = secrets.token_hex(32)
  os.environ['PAIKU_SECURITY_PASSWORD_SALT'] = secrets.token_hex(32)
  os.environ['PAIKU_DB_URL'] = pg_db_url
  os.environ['PAIKU_POSTGRES_PASSWORD'] = pw_part
  os.environ['PUBLIC_URL'] = 'https://paiku.test/'
  os.environ['SESSION_COOKIE_SECURE'] = 'false'
  os.environ['TRUSTED_PROXY_HOPS'] = '0'
  os.environ['RATELIMIT_ENABLED'] = 'false'
  os.environ['OTEL_TRACES_EXPORTER'] = 'none'
  os.environ['LOGGING_FILE'] = '-'

  from flask_migrate import upgrade

  from app import create_app
  from app.models import DB
  from scripts.apply_db_ddl import apply_ddl

  # Ensure schemas exist; initialize current SQLAlchemy baseline on fresh DB, then apply DDL.
  with psycopg.connect(pg_db_url.replace('postgresql+psycopg://', 'postgresql://', 1), autocommit=True) as conn:
    with conn.cursor() as cur:
      for schema in ('tenant', 'service', 'pv', 'costs', 'task'):
        cur.execute(f'CREATE SCHEMA IF NOT EXISTS {schema}')

  app, _mail = create_app(
    test_config={
      'TESTING': True,
      'SQLALCHEMY_DATABASE_URI': pg_db_url,
      'PUBLIC_URL': 'https://paiku.test/',
      'SESSION_COOKIE_SECURE': False,
      'TRUSTED_PROXY_HOPS': 0,
      'RATELIMIT_ENABLED': False,
      'WTF_CSRF_ENABLED': True,
      'MAIL_SUPPRESS_SEND': True,
      'OTEL_TRACES_EXPORTER': 'none',
    },
    init_db=False,
  )

  with app.app_context():
    DB.create_all()
    from flask_migrate import stamp, upgrade
    stamp(directory=str(REPO_ROOT / 'migrations'), revision='a5e0b7c2d9f1')
    upgrade(directory=str(REPO_ROOT / 'migrations'), revision='head')
    apply_ddl(pg_db_url, include_schemas=False)
    DB.session.remove()

  yield app


@pytest.fixture()
def db_session(flask_app):
  """Provide a clean PostgreSQL state before each test."""
  from sqlalchemy import text

  from app.models import DB

  with flask_app.app_context():
    DB.session.rollback()
    DB.session.execute(
      text(
        'TRUNCATE TABLE costs.energa_bills, costs.energa_tariff, '
        'pv.energy_storage_daily, pv.energy_age, pv.energy, pv.energa_storage, '
        'pv.energa, pv.solaredge, service.energa, service.solaredge, task.sync, '
        'tenant.password_reset_token, tenant.power, tenant."user", tenant.profile '
        'RESTART IDENTITY CASCADE'
      )
    )
    DB.session.commit()
    yield DB.session
    DB.session.rollback()
    DB.session.remove()


def _create_tenant_and_user(email: str, login: str, password: str, is_admin: bool = False, is_demo: bool = False):
  from app.models import DB
  from app.models.tenant import PowerModel, ProfileModel, UserModel

  tenant = ProfileModel(
    tenant_uuid=str(uuid.uuid4()),
    active_since=datetime(2024, 1, 1),
    is_demo=is_demo,
  )
  DB.session.add(tenant)
  DB.session.flush()

  power = PowerModel(
    tenant_id=tenant.id,
    peak_value=6.0,
    vstorage_coef=0.8,
    valid_from=datetime(2022, 1, 1),
  )
  user = UserModel(
    tenant_id=tenant.id,
    email=email,
    login=login,
    is_admin=is_admin,
    is_disabled=False,
  )
  user.set_password(password)
  DB.session.add_all([power, user])
  DB.session.commit()
  return {'tenant_id': tenant.id, 'tenant_uuid': tenant.tenant_uuid, 'user_id': user.id, 'login': login, 'email': email, 'password': password}


@pytest.fixture()
def make_tenant_user(flask_app, db_session):
  def _factory(email=None, login=None, password='TestPassword123!', is_admin=False, is_demo=False):
    tag = uuid.uuid4().hex[:8]
    with flask_app.app_context():
      return _create_tenant_and_user(
        email or f'user-{tag}@example.com',
        login or f'user_{tag}',
        password,
        is_admin=is_admin,
        is_demo=is_demo,
      )
  return _factory


@pytest.fixture()
def tenant_user(make_tenant_user):
  return make_tenant_user(email='owner@example.com', login='owner_user', password='OwnerPassword123!')


@pytest.fixture()
def other_tenant_user(make_tenant_user):
  return make_tenant_user(email='other@example.com', login='other_user', password='OtherPassword123!')


@pytest.fixture()
def admin_user(make_tenant_user):
  return make_tenant_user(email='admin@example.com', login='admin_user', password='AdminPassword123!', is_admin=True)


@pytest.fixture()
def client(flask_app, db_session):
  """Unauthenticated Flask test client with CSRF enabled."""
  return flask_app.test_client()


def login_client(test_client, flask_app, user_info: dict):
  """Authenticate *test_client* cleanly via Flask-Login session keys."""
  with test_client.session_transaction() as sess:
    sess['_user_id'] = str(user_info['user_id'])
    sess['_fresh'] = True
    sess['is_demo_tenant'] = False
  return test_client


def csrf_token_for(test_client, flask_app, path: str = '/profile/credentials') -> str:
  """Fetch a real CSRF token rendered by Flask-WTF inside the active session."""
  import re
  html = test_client.get(path).get_data(as_text=True)
  match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
  if match:
    return match.group(1)
  with flask_app.test_request_context('/'):
    from flask_wtf.csrf import generate_csrf
    token = generate_csrf()
    with test_client.session_transaction() as sess:
      sess['csrf_token'] = sess.get('csrf_token', token)
    return token


@pytest.fixture()
def auth_client(flask_app, db_session, tenant_user):
  """Authenticated Flask test client for ``tenant_user`` (CSRF disabled only via helper? No, kept realistic)."""
  prev = flask_app.config.get('WTF_CSRF_ENABLED', True)
  flask_app.config['WTF_CSRF_ENABLED'] = False
  c = flask_app.test_client()
  login_client(c, flask_app, tenant_user)
  try:
    yield c
  finally:
    flask_app.config['WTF_CSRF_ENABLED'] = prev


@pytest.fixture()
def csrf_auth_client(flask_app, db_session, tenant_user):
  """Authenticated Flask test client with CSRF STRICTLY enabled."""
  flask_app.config['WTF_CSRF_ENABLED'] = True
  c = flask_app.test_client()
  login_client(c, flask_app, tenant_user)
  return c
