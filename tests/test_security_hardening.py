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
"""Security hardening tests: tenant isolation, CSRF, GET 405, rate limits, decrypt cache, ProxyFix."""
import re
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from werkzeug.middleware.proxy_fix import ProxyFix

from app import create_app
from app.models import DB
from app.models.costs import EnergaBillsModel, EnergaTariffModel
from app.models.service import EnergaModel, SolaredgeModel
from tests.conftest import csrf_token_for, login_client

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_cross_tenant_404_isolation(flask_app, auth_client, tenant_user, other_tenant_user):
  with flask_app.app_context():
    other_bill = EnergaBillsModel(
      tenant_id=other_tenant_user['tenant_id'],
      period_start=datetime(2025, 1, 1),
      period_end=datetime(2025, 2, 1),
      consumed_in_total=100.0,
      consumed_from_energa=50.0,
      active_energy_excise=0.0,
    )
    other_tariff = EnergaTariffModel(
      tenant_id=other_tenant_user['tenant_id'],
      valid_from=datetime(2025, 1, 1),
      active_energy_price=0.5,
      variable_network_fee=0.2,
      quality_fee=0.01,
      oze_fee=0.002,
      cogeneration_fee=0.003,
      subcription_fee=3.0,
      fixed_network_fee=6.0,
      transitional_fee=0.3,
      power_fee=10.0,
      vat=23,
    )
    DB.session.add_all([other_bill, other_tariff])
    DB.session.commit()
    bid, tid = other_bill.id, other_tariff.id

  assert auth_client.get(f'/costs/bill/{bid}').status_code == 404
  assert auth_client.post(f'/costs/bill/{bid}', data={'bill_period_start': '2025-01-01', 'bill_period_end': '2025-02-01'}).status_code == 404
  assert auth_client.post(f'/costs/bill/{bid}/delete').status_code == 404

  assert auth_client.get(f'/costs/tariff/{tid}').status_code == 404
  assert auth_client.post(f'/costs/tariff/{tid}', data={'tariff_valid_from': '2025-01-01'}).status_code == 404
  assert auth_client.post(f'/costs/tariff/{tid}/delete').status_code == 404

  assert auth_client.post(f"/tasks/schedule_sync/{other_tenant_user['tenant_uuid']}").status_code == 404

  # Verify rows survived cross-tenant attack
  with flask_app.app_context():
    assert DB.session.get(EnergaBillsModel, bid) is not None
    assert DB.session.get(EnergaTariffModel, (tid, other_tenant_user['tenant_id'])) is not None


def test_csrf_rejects_post_without_token_before_handler(flask_app, csrf_auth_client, tenant_user, admin_user):
  for path in (
    '/costs/bill',
    '/costs/tariff',
    '/profile/credentials',
    f"/tasks/schedule_sync/{tenant_user['tenant_uuid']}",
    f"/admin/tenants/{tenant_user['tenant_id']}/actions/sync",
  ):
    resp = csrf_auth_client.post(path, data={})
    assert resp.status_code == 400, f'Expected CSRF 400 for {path}, got {resp.status_code}'


def test_all_post_templates_contain_csrf_token():
  form_pat = re.compile(r'<form\b[^>]*method\s*=\s*["\']?post["\']?[^>]*>(.*?)</form>', re.IGNORECASE | re.DOTALL)
  checked = 0
  for tpl in (REPO_ROOT / 'app' / 'templates').rglob('*.html'):
    content = tpl.read_text(encoding='utf-8')
    for match in form_pat.finditer(content):
      checked += 1
      assert 'csrf_token' in match.group(1), f'Missing csrf_token inside POST form in {tpl}'
  assert checked >= 8


def test_get_returns_405_on_destructive_routes(auth_client, tenant_user):
  for path in (
    '/costs/bill/1/delete',
    '/costs/tariff/1/delete',
    f"/admin/tenants/{tenant_user['tenant_id']}/actions/disable",
    f"/admin/tenant/{tenant_user['tenant_id']}/users/action/deactivate",
    f"/tasks/schedule_sync/{tenant_user['tenant_uuid']}",
  ):
    assert auth_client.get(path).status_code == 405, f'Expected 405 for GET {path}'


def test_login_rate_limiting_returns_429_non_enumerating(pg_db_url, db_session, tenant_user):
  rl_app, _ = create_app(
    test_config={
      'TESTING': True,
      'SQLALCHEMY_DATABASE_URI': pg_db_url,
      'PUBLIC_URL': 'https://paiku.test/',
      'SESSION_COOKIE_SECURE': False,
      'TRUSTED_PROXY_HOPS': 0,
      'RATELIMIT_ENABLED': True,
      'RATELIMIT_DEFAULT': '100 per hour',
      'RATELIMIT_LOGIN': '2 per minute',
      'WTF_CSRF_ENABLED': True,
      'OTEL_TRACES_EXPORTER': 'none',
    },
    init_db=False,
  )
  c = rl_app.test_client()
  token = csrf_token_for(c, rl_app, '/profile/login')
  r1 = c.post('/profile/login', data={'csrf_token': token, 'login': 'rate_test_user', 'password': 'bad'})
  r2 = c.post('/profile/login', data={'csrf_token': token, 'login': 'rate_test_user', 'password': 'bad'})
  r3 = c.post('/profile/login', data={'csrf_token': token, 'login': 'rate_test_user', 'password': 'bad'})
  assert r1.status_code == 200
  assert r2.status_code == 200
  assert r3.status_code == 429
  assert 'Nieprawidłowe dane logowania lub zbyt wiele prób' in r1.get_data(as_text=True)
  assert 'Nieprawidłowe dane logowania lub zbyt wiele prób' in r3.get_data(as_text=True)


def test_zero_decryption_on_credentials_get(flask_app, auth_client, tenant_user):
  with flask_app.app_context():
    en = EnergaModel(tenant_id=tenant_user['tenant_id'], login='enc-user')
    en.password = 'secret-energa'
    se = SolaredgeModel(tenant_id=tenant_user['tenant_id'], site_id=123456, auth_mode='fleet')
    se.api_key = 'fleet-secret-key'
    DB.session.add_all([en, se])
    DB.session.commit()

  with patch('app.enc.decrypt_secret', side_effect=AssertionError('decrypt_secret must not run on GET')):
    resp = auth_client.get('/profile/credentials')
  assert resp.status_code == 200
  body = resp.get_data(as_text=True)
  assert 'secret-energa' not in body
  assert 'fleet-secret-key' not in body


def test_error_page_allowlist(client):
  for code in (401, 403, 404, 500):
    assert client.get(f'/errors/{code}').status_code == code
  assert client.get('/errors/200').status_code == 404
  assert client.get('/errors/418').status_code == 404


def test_proxyfix_honors_trusted_proxy_hops():
  app_zero, _ = create_app(test_config={'TRUSTED_PROXY_HOPS': 0, 'OTEL_TRACES_EXPORTER': 'none', 'SESSION_TYPE': 'null', 'RATELIMIT_ENABLED': False}, init_db=False)
  assert not isinstance(app_zero.wsgi_app, ProxyFix)
  app_two, _ = create_app(test_config={'TRUSTED_PROXY_HOPS': 2, 'OTEL_TRACES_EXPORTER': 'none', 'SESSION_TYPE': 'null', 'RATELIMIT_ENABLED': False}, init_db=False)
  assert isinstance(app_two.wsgi_app, ProxyFix)
  assert app_two.wsgi_app.x_for == 2
