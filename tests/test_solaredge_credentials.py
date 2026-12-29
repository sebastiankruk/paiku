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
"""Service-level SolarEdge OAuth, Fleet API key, and non-echoing credential UI tests."""
from urllib.parse import parse_qs, urlparse

import pytest

FLEET_KEY = 'super-secret-fleet-api-key'
ENERGA_PASS = 'super-secret-energa-pass'
SVC_CID = 'svc-client-id'
SVC_SECRET = 'svc-client-secret'


def _solaredge(tenant_id):
  from app.models.service import SolaredgeModel
  return SolaredgeModel.query.filter_by(tenant_id=tenant_id).first()


def _energa(tenant_id):
  from app.models.service import EnergaModel
  return EnergaModel.query.filter_by(tenant_id=tenant_id).first()


@pytest.fixture(autouse=True)
def configure_service_oauth(monkeypatch, flask_app):
  from app.sync import PVStatsSync
  monkeypatch.setattr(PVStatsSync, 'list_sync_errors', classmethod(lambda cls, tenant_id: set()), raising=False)
  flask_app.config['SOLAREDGE_CLIENT_ID'] = SVC_CID
  flask_app.config['SOLAREDGE_CLIENT_SECRET'] = SVC_SECRET
  flask_app.config['SOLAREDGE_AUTHORIZE_URL'] = 'https://connect.solaredge.com/authorize'
  flask_app.config['SOLAREDGE_TOKEN_URL'] = 'https://monitoringapi.solaredge.com/v2/oauth2/token'


def test_fleet_and_energa_secrets_encrypted_and_never_rendered(auth_client, flask_app, tenant_user):
  res = auth_client.post('/profile/credentials', data={
    'eo_login': 'energa_user',
    'eo_password': ENERGA_PASS,
    'se_site_id': '123456',
    'se_fleet_api_key': FLEET_KEY,
  })
  assert res.status_code == 200
  page = auth_client.get('/profile/credentials').get_data(as_text=True)
  assert FLEET_KEY not in page
  assert ENERGA_PASS not in page
  assert SVC_SECRET not in page
  with flask_app.app_context():
    se_row = _solaredge(tenant_user['tenant_id'])
    eo_row = _energa(tenant_user['tenant_id'])
    assert se_row.auth_mode == 'fleet' and se_row.site_id == 123456
    assert FLEET_KEY not in se_row._api_key and se_row.api_key == FLEET_KEY
    assert ENERGA_PASS not in eo_row._password and eo_row.password == ENERGA_PASS


def test_blank_submission_preserves_stored_secrets(auth_client, flask_app, tenant_user):
  auth_client.post('/profile/credentials', data={
    'eo_login': 'energa_user',
    'eo_password': ENERGA_PASS,
    'se_site_id': '123456',
    'se_fleet_api_key': FLEET_KEY,
  })
  auth_client.post('/profile/credentials', data={
    'eo_login': 'energa_user',
    'eo_password': '',
    'se_site_id': '123456',
    'se_fleet_api_key': '',
  })
  with flask_app.app_context():
    assert _solaredge(tenant_user['tenant_id']).api_key == FLEET_KEY
    assert _energa(tenant_user['tenant_id']).password == ENERGA_PASS


def test_authorize_uses_service_oauth_without_per_user_inputs(auth_client):
  r = auth_client.get('/profile/solaredge/authorize')
  assert r.status_code == 302
  u = urlparse(r.headers['Location'])
  q = parse_qs(u.query)
  assert (u.netloc, u.path) == ('connect.solaredge.com', '/authorize')
  assert q['client_id'] == [SVC_CID]
  assert set(q) == {'client_id', 'external_id'}
  assert SVC_SECRET not in r.headers['Location']
  with auth_client.session_transaction() as s:
    assert s['solaredge_oauth_state'] == q['external_id'][0]


def test_authorize_warns_when_service_oauth_unconfigured(auth_client, flask_app):
  flask_app.config['SOLAREDGE_CLIENT_ID'] = ''
  flask_app.config['SOLAREDGE_CLIENT_SECRET'] = ''
  r = auth_client.get('/profile/solaredge/authorize')
  assert r.status_code == 302 and '/profile/credentials' in r.headers['Location']


@pytest.mark.parametrize('state', [None, 'wrong'])
def test_callback_rejects_missing_or_wrong_external_id(auth_client, monkeypatch, state):
  from app.ingest import solaredge
  called = []
  monkeypatch.setattr(solaredge, 'exchange_code', lambda *a, **k: called.append(1))
  with auth_client.session_transaction() as s:
    s['solaredge_oauth_state'] = 'expected'
  url = '/profile/solaredge/callback?code=abc&site_id=77' + (f'&external_id={state}' if state else '')
  assert auth_client.get(url).status_code == 302
  assert called == []


def test_callback_creates_oauth_row_with_service_credentials(auth_client, flask_app, tenant_user, monkeypatch):
  from app.ingest import solaredge
  seen = {}

  def fake_exchange(creds, code, client_id=None, client_secret=None, **kw):
    seen['cid'] = client_id
    seen['csec'] = client_secret
    creds.access_token = 'at-new'
    creds.refresh_token = 'rt-new'

  monkeypatch.setattr(solaredge, 'exchange_code', fake_exchange)
  with auth_client.session_transaction() as s:
    s['solaredge_oauth_state'] = 'good'
  res = auth_client.get('/profile/solaredge/callback?code=abc&site_id=2951500&external_id=good')
  assert res.status_code == 302
  assert seen == {'cid': SVC_CID, 'csec': SVC_SECRET}
  with flask_app.app_context():
    row = _solaredge(tenant_user['tenant_id'])
    assert row is not None
    assert row.auth_mode == 'oauth' and row.site_id == 2951500
    assert row.refresh_token == 'rt-new'


def test_disconnect_solaredge_deletes_row(auth_client, flask_app, tenant_user):
  auth_client.post('/profile/credentials', data={'se_site_id': '999', 'se_fleet_api_key': FLEET_KEY})
  auth_client.post('/profile/credentials', data={'action': 'disconnect_solaredge'})
  with flask_app.app_context():
    assert _solaredge(tenant_user['tenant_id']) is None
