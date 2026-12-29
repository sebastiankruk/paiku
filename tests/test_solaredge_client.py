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
"""Unit tests for the SolarEdge V2 client (uses fake HTTP; endpoint shapes are assumptions, see task 1.3)"""
import importlib.util
import pathlib
from datetime import UTC, date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

# Load the module by path so tests do not need the whole Flask app (and its config) to import.
_spec = importlib.util.spec_from_file_location(
  'solaredge_client', pathlib.Path(__file__).parent.parent / 'app' / 'ingest' / 'solaredge.py')
se = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(se)


class Resp:
  def __init__(self, status, body=None):
    self.status_code, self._body = status, body or {}

  def json(self):
    return self._body


class FakeSession:
  def __init__(self, gets=(), posts=()):
    self.gets, self.posts, self.calls = list(gets), list(posts), []

  def get(self, url, **kw):
    self.calls.append(('get', url, kw))
    return self.gets.pop(0)

  def post(self, url, **kw):
    self.calls.append(('post', url, kw))
    return self.posts.pop(0)


def creds(**kw):
  d = {
    'auth_mode': 'oauth', 'client_id': 'cid', 'client_secret': 'sec', 'refresh_token': 'rt',
    'api_key': None, 'access_token': 'at',
    'token_expires_at': datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1),
  }
  d.update(kw)
  return SimpleNamespace(**d)


ENERGY = {'period': {'from': '2026-10-31T12:00:00+01:00', 'to': '2026-11-02T12:00:00+01:00'}, 'unit': 'Wh', 'resolution': 'QUARTER_HOUR',
          'values': [{'date': '2026-10-31T23:45:00+01:00', 'value': 70},  # previous local day: dropped
                     {'date': '2026-11-01T10:00:00+01:00', 'value': 500},
                     {'date': '2026-11-01T10:15:00+01:00', 'value': None},
                     {'date': '2026-11-02T00:00:00+01:00', 'value': 80}]}  # next local day: dropped


def client(c, session, **kw):
  kw.setdefault('client_id', 'svc-cid')
  kw.setdefault('client_secret', 'svc-sec')
  return se.SolarEdgeV2Client(c, session=session, sleep=lambda s: None, **kw)


def test_energy_converted_to_utc_kwh():
  r = client(creds(), FakeSession(gets=[Resp(200, ENERGY)])).get_energy_15min(1, date(2026, 11, 1))
  assert r == [{'ts': datetime(2026, 11, 1, 9, 0), 'value': 0.5}]


def test_expired_token_refreshes_and_persists():
  saved = []
  c = creds(client_id=None, client_secret=None, token_expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=10))
  s = FakeSession(gets=[Resp(200, ENERGY)], posts=[Resp(200, {'access_token': 'new', 'refresh_token': 'rt2', 'expires_in': 3600})])
  se.SolarEdgeV2Client(
      c, on_tokens_updated=saved.append, session=s, client_id='svc-cid', client_secret='svc-sec'
  ).get_energy_15min(1, date(2026, 11, 1))
  assert c.access_token == 'new' and c.refresh_token == 'rt2' and c in saved
  assert s.calls[1][2]['headers']['Authorization'] == 'Bearer new'


def test_401_refreshes_once_then_retries():
  s = FakeSession(gets=[Resp(401), Resp(200, ENERGY)], posts=[Resp(200, {'access_token': 'n2'})])
  assert client(creds(), s).get_energy_15min(1, date(2026, 11, 1))


def test_invalid_grant_is_auth_error():
  s = FakeSession(posts=[Resp(400, {'error': 'invalid_grant'})])
  with pytest.raises(se.SolarEdgeAuthError):
    client(creds(access_token=None), s).get_energy_15min(1, date(2026, 11, 1))


def test_503_retried_then_transient():
  s = FakeSession(gets=[Resp(503)] * 3)
  with pytest.raises(se.SolarEdgeTransientError):
    client(creds(), s).get_energy_15min(1, date(2026, 11, 1))
  assert len(s.calls) == 3


def test_legacy_mode_makes_no_request():
  s = FakeSession()
  with pytest.raises(se.SolarEdgeAuthError):
    client(creds(auth_mode='v1_legacy'), s).get_energy_15min(1, date(2026, 11, 1))
  assert s.calls == []


def test_authorize_url_is_solaredge_connect_with_client_and_external_id_only():
  from urllib.parse import parse_qs, urlparse
  u = urlparse(se.build_authorize_url('cid', 'nonce'))
  assert (u.scheme, u.netloc, u.path) == ('https', 'connect.solaredge.com', '/authorize')
  assert parse_qs(u.query) == {'client_id': ['cid'], 'external_id': ['nonce']}


def test_exchange_code_stores_tokens():
  c = creds(access_token=None, refresh_token=None, token_expires_at=None, client_id=None, client_secret=None)
  s = FakeSession(posts=[Resp(200, {'access_token': 'a', 'refresh_token': 'r', 'expires_in': 7200})])
  se.exchange_code(c, 'code', client_id='svc-cid', client_secret='svc-sec', session=s)
  assert (c.access_token, c.refresh_token) == ('a', 'r') and c.token_expires_at
  url, body = s.calls[0][1], s.calls[0][2]['json']
  assert url == 'https://monitoringapi.solaredge.com/v2/oauth2/token'
  assert body == {'grant_type': 'authorization_code', 'code': 'code', 'client_id': 'svc-cid', 'client_secret': 'svc-sec'}


def test_exchange_code_rejected():
  with pytest.raises(se.SolarEdgeAuthError):
    se.exchange_code(creds(), 'bad', session=FakeSession(posts=[Resp(400)]))


def test_daily_call_cap():
  c = creds(calls_day=None, calls_today=0)
  s = FakeSession(gets=[Resp(200, ENERGY)] * 3)
  cl = client(c, s, daily_call_cap=2)
  cl.get_energy_15min(1, date(2026, 11, 1))
  cl.get_energy_15min(1, date(2026, 11, 2))
  with pytest.raises(se.SolarEdgeTransientError):
    cl.get_energy_15min(1, date(2026, 11, 3))
  assert len(s.calls) == 2 and c.calls_today == 2


def test_counter_resets_on_new_day():
  c = creds(calls_day=date(2020, 1, 1), calls_today=999)
  client(c, FakeSession(gets=[Resp(200, ENERGY)])).get_energy_15min(1, date(2026, 11, 1))
  assert c.calls_today == 1


def test_refresh_sends_json_body():
  s = FakeSession(gets=[Resp(200, ENERGY)], posts=[Resp(200, {'access_token': 'n', 'refresh_token': 'r2', 'expires_in': 7200})])
  client(creds(access_token=None, client_id=None, client_secret=None), s).get_energy_15min(1, date(2026, 11, 1))
  assert s.calls[0][2]['json'] == {'grant_type': 'refresh_token', 'refresh_token': 'rt', 'client_id': 'svc-cid', 'client_secret': 'svc-sec'}


def test_fleet_api_key_sends_x_api_key_header():
  c = creds(auth_mode='fleet', api_key='fleet-secret-key', refresh_token=None, access_token=None)
  s = FakeSession(gets=[Resp(200, ENERGY)])
  res = client(c, s).get_energy_15min(1, date(2026, 11, 1))
  assert res == [{'ts': datetime(2026, 11, 1, 9, 0), 'value': 0.5}]
  assert s.calls[0][2]['headers'] == {'X-API-Key': 'fleet-secret-key'}


def test_fleet_api_key_missing_raises_auth_error():
  c = creds(auth_mode='fleet', api_key=None)
  with pytest.raises(se.SolarEdgeAuthError):
    client(c, FakeSession()).get_energy_15min(1, date(2026, 11, 1))


class RespH(Resp):
  def __init__(self, status, headers):
    super().__init__(status)
    self.headers = headers


def test_429_credit_limit_is_not_retried():
  s = FakeSession(gets=[RespH(429, {'x-ratelimit-remaining-minute': '50'})] * 3)
  with pytest.raises(se.SolarEdgeCreditLimitError):
    client(creds(), s).get_energy_15min(1, date(2026, 11, 1))
  assert len(s.calls) == 1


def test_429_rate_limit_honours_retry_after():
  slept = []
  s = FakeSession(gets=[RespH(429, {'x-ratelimit-remaining-minute': '0', 'retry-after': '7'}), Resp(200, ENERGY)])
  cl = se.SolarEdgeV2Client(creds(), session=s, sleep=slept.append)
  assert cl.get_energy_15min(1, date(2026, 11, 1)) and slept == [7]


def test_energy_request_uses_v2_params_with_timezone_aware_window():
  s = FakeSession(gets=[Resp(200, ENERGY)])
  client(creds(), s).get_energy_15min(77, date(2026, 11, 1))
  _, url, kw = s.calls[0]
  assert url == 'https://monitoringapi.solaredge.com/v2/sites/77/energy'
  assert kw['params'] == {'resolution': 'QUARTER_HOUR', 'from': '2026-10-31T12:00:00Z', 'to': '2026-11-02T12:00:00Z'}


def test_energy_request_multi_day_range_capped_at_6_days():
  multi_body = {
    'period': {'from': '2026-10-31T12:00:00+01:00', 'to': '2026-11-07T12:00:00+01:00'},
    'unit': 'WH', 'resolution': 'QUARTER_HOUR',
    'values': [
      {'timestamp': '2026-10-31T23:45:00+01:00', 'value': 100},  # out of range (before start)
      {'timestamp': '2026-11-01T10:00:00+01:00', 'value': 500},  # in range (day 1)
      {'timestamp': '2026-11-06T15:00:00+01:00', 'value': 1200}, # in range (day 6)
      {'timestamp': '2026-11-07T08:00:00+01:00', 'value': 300},  # out of range (capped at 6 days)
    ]
  }
  s = FakeSession(gets=[Resp(200, multi_body)])
  res = client(creds(), s).get_energy_15min(77, date(2026, 11, 1), end_day=date(2026, 11, 10))
  _, _, kw = s.calls[0]
  # 2026-11-01 .. 2026-11-06 (6 days) -> from 2026-10-31T12:00:00Z to 2026-11-07T12:00:00Z (exactly 7 days)
  assert kw['params'] == {'resolution': 'QUARTER_HOUR', 'from': '2026-10-31T12:00:00Z', 'to': '2026-11-07T12:00:00Z'}
  assert res == [
    {'ts': datetime(2026, 11, 1, 9, 0), 'value': 0.5},
    {'ts': datetime(2026, 11, 6, 14, 0), 'value': 1.2},
  ]


def test_data_period_uses_total_energy_and_local_dates():
  body = {'period': {'from': '2020-03-01T00:00:00+01:00', 'to': '2026-11-09T00:00:00+01:00'}, 'unit': 'Wh', 'resolution': 'TOTAL',
          'values': [{'date': '2020-03-01T00:00:00+01:00', 'value': 123456}]}
  s = FakeSession(gets=[Resp(200, body)])
  assert client(creds(), s).get_data_period(77) == (date(2020, 3, 1), date(2026, 11, 9))
  p = s.calls[0][2]['params']
  assert p['resolution'] == 'TOTAL' and p['from'] == '2000-01-01T00:00:00Z' and p['to'].endswith('Z')


@pytest.mark.parametrize('values', [[], [None], [{'date': '2026-11-01T00:00:00+01:00', 'value': None}]])
def test_data_period_without_data_raises(values):
  body = {'period': {'from': '2000-01-01T00:00:00Z', 'to': '2026-11-10T00:00:00Z'}, 'values': values}
  with pytest.raises(se.SolarEdgeError):
    client(creds(), FakeSession(gets=[Resp(200, body)])).get_data_period(77)


def test_unknown_value_shape_is_an_error_not_empty():
  with pytest.raises(se.SolarEdgeError):
    se._parse_energy({'unit': 'Wh', 'values': [{'foo': 'x', 'value': 1}]})
