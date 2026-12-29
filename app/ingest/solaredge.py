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
app/ingest/solaredge.py

Thin client for the SolarEdge Monitoring API V2.

Supports two authentication modes:
- ``oauth`` (default): Service-level OAuth 2.0 application credentials
  (``PAIKU_SOLAREDGE_CLIENT_ID`` / ``PAIKU_SOLAREDGE_CLIENT_SECRET`` in ``.env``) with
  per-tenant encrypted refresh/access tokens.
- ``fleet`` (optional, also accepts ``api_key`` alias): Per-tenant Fleet Access API key
  sent in the ``X-API-Key`` header.
"""
import time
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

import requests

BASE_URL = 'https://monitoringapi.solaredge.com/v2'
DEFAULT_TOKEN_URL = f'{BASE_URL}/oauth2/token'
DEFAULT_AUTHORIZE_URL = 'https://connect.solaredge.com/authorize'
REFRESH_MARGIN = timedelta(seconds=60)
TIMEOUT = 30
MAX_ATTEMPTS = 3
DEFAULT_DAILY_CALL_CAP = 300
MAX_QUARTER_HOUR_DAYS = 6  # V2 QUARTER_HOUR allows 7 days; 6 days + +/-12h padding = 7 days


class SolarEdgeError(Exception):
  """Base class for SolarEdge client errors."""


class SolarEdgeAuthError(SolarEdgeError):
  """Credentials are missing, invalid, revoked, or API version retired; reconnect required."""


class SolarEdgeTransientError(SolarEdgeError):
  """Temporary failure (5xx, 429 rate limit, network); safe to retry later."""


class SolarEdgeCreditLimitError(SolarEdgeTransientError):
  """Monthly credit limit reached: retrying does not help until the billing cycle resets."""


class SolarEdgeV2Client:
  """Fetches site data from SolarEdge V2 using service-level OAuth2 or per-tenant Fleet key."""

  def __init__(
      self,
      credentials,
      on_tokens_updated=None,
      session=None,
      sleep=time.sleep,
      daily_call_cap: int | None = None,
      client_id: str | None = None,
      client_secret: str | None = None,
      token_url: str | None = None,
  ):
    self.credentials = credentials
    self.on_tokens_updated = on_tokens_updated
    self.session = session or requests.Session()
    self._sleep = sleep
    self.daily_call_cap = daily_call_cap
    self.client_id = client_id
    self.client_secret = client_secret
    self.token_url = token_url or DEFAULT_TOKEN_URL

  def _resolve_oauth_client(self) -> tuple[str | None, str | None]:
    """Return service-level OAuth client credentials, falling back to row fields if present."""
    cid = self.client_id or getattr(self.credentials, 'client_id', None)
    csec = self.client_secret or getattr(self.credentials, 'client_secret', None)
    return cid, csec

  # -- auth ---------------------------------------------------------------
  def _headers(self) -> dict:
    mode = self.credentials.auth_mode
    if mode == 'oauth':
      return {'Authorization': f'Bearer {self._access_token()}'}
    if mode in ('fleet', 'api_key'):
      api_key = getattr(self.credentials, 'api_key', None)
      if not api_key:
        raise SolarEdgeAuthError('Fleet API key missing')
      return {'X-API-Key': api_key}
    raise SolarEdgeAuthError(f'Unsupported auth mode: {mode}')

  def _access_token(self, force_refresh: bool = False) -> str:
    c = self.credentials
    now = datetime.now(UTC).replace(tzinfo=None)
    if (
        not force_refresh
        and c.access_token
        and c.token_expires_at
        and c.token_expires_at - now > REFRESH_MARGIN
    ):
      return c.access_token
    return self._refresh(c, now)

  def _refresh(self, c, now: datetime) -> str:
    client_id, client_secret = self._resolve_oauth_client()
    if not (client_id and client_secret and c.refresh_token):
      raise SolarEdgeAuthError('OAuth credentials incomplete')
    try:
      r = self.session.post(
          self.token_url,
          json={
              'grant_type': 'refresh_token',
              'refresh_token': c.refresh_token,
              'client_id': client_id,
              'client_secret': client_secret,
          },
          timeout=TIMEOUT,
      )
    except requests.RequestException as e:
      raise SolarEdgeTransientError(f'token endpoint unreachable: {type(e).__name__}') from e
    if r.status_code in (400, 401, 403):
      raise SolarEdgeAuthError(f'token refresh rejected ({r.status_code})')
    if r.status_code >= 500 or r.status_code == 429:
      raise SolarEdgeTransientError(f'token endpoint status {r.status_code}')
    body = r.json()
    c.access_token = body['access_token']
    if body.get('refresh_token'):
      c.refresh_token = body['refresh_token']
    c.token_expires_at = now + timedelta(seconds=int(body.get('expires_in', 3600)))
    if self.on_tokens_updated:
      self.on_tokens_updated(c)
    return c.access_token

  # -- transport ----------------------------------------------------------
  def _count_call(self) -> None:
    """Record one API call for today; raise when the per-tenant daily cap is reached."""
    c = self.credentials
    cap = self.daily_call_cap if self.daily_call_cap is not None else DEFAULT_DAILY_CALL_CAP
    today = datetime.now(UTC).date()
    if getattr(c, 'calls_day', None) != today:
      c.calls_day, c.calls_today = today, 0
    if (c.calls_today or 0) >= cap:
      raise SolarEdgeTransientError(f'daily SolarEdge call cap ({cap}) reached')
    c.calls_today = (c.calls_today or 0) + 1
    if self.on_tokens_updated:
      self.on_tokens_updated(c)

  def _get(self, path: str, params: dict | None = None) -> dict:
    refreshed = False
    last: SolarEdgeTransientError | None = None
    for attempt in range(MAX_ATTEMPTS):
      self._count_call()
      try:
        r = self.session.get(
            f'{BASE_URL}{path}', params=params, headers=self._headers(), timeout=TIMEOUT
        )
      except requests.RequestException as e:
        last = SolarEdgeTransientError(f'request failed: {type(e).__name__}')
      else:
        if r.status_code == 401 and self.credentials.auth_mode == 'oauth' and not refreshed:
          refreshed = True
          self._access_token(force_refresh=True)
          continue
        if r.status_code in (401, 403, 410):
          raise SolarEdgeAuthError(f'SolarEdge rejected request ({r.status_code})')
        if r.status_code == 429:
          headers = getattr(r, 'headers', None) or {}
          remaining = headers.get('x-ratelimit-remaining-minute')
          if remaining is not None and int(remaining) > 0:
            raise SolarEdgeCreditLimitError('SolarEdge monthly credit limit reached')
          retry_after = headers.get('retry-after')
          last = SolarEdgeTransientError('SolarEdge rate limit exceeded')
          if attempt < MAX_ATTEMPTS - 1:
            wait_sec = min(int(retry_after), 60) if retry_after else 60
            self._sleep(wait_sec)
            continue
        elif r.status_code >= 500:
          last = SolarEdgeTransientError(f'SolarEdge status {r.status_code}')
        elif r.status_code >= 400:
          raise SolarEdgeError(f'SolarEdge status {r.status_code}')
        else:
          return r.json()
      if attempt < MAX_ATTEMPTS - 1:
        self._sleep(2 ** attempt)
    assert last is not None
    raise last

  # -- public API ---------------------------------------------------------
  def get_data_period(self, site_id) -> tuple[date, date]:
    """Return ``(first, last)`` local date with data for the site."""
    now = datetime.now(UTC)
    body = self._get(
        f'/sites/{site_id}/energy',
        {
            'resolution': 'TOTAL',
            'from': '2000-01-01T00:00:00Z',
            'to': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
        },
    )
    values = body.get('values') or []
    if not values or values[0] is None or (isinstance(values[0], dict) and values[0].get('value') is None):
      raise SolarEdgeError('SolarEdge site has no data yet')
    period = body.get('period') or {}
    try:
      return (date.fromisoformat(str(period['from'])[:10]), date.fromisoformat(str(period['to'])[:10]))
    except (KeyError, ValueError) as e:
      raise SolarEdgeError('unexpected SolarEdge energy period payload') from e

  def get_energy_15min(self, site_id, day: date, end_day: date | None = None) -> list:
    """Return ``[{'ts': naive UTC datetime, 'value': kWh}]`` for a local day or range."""
    if isinstance(day, str):
      day = date.fromisoformat(day)
    if end_day is None:
      end_day = day
    elif isinstance(end_day, str):
      end_day = date.fromisoformat(end_day)
    if (end_day - day).days >= MAX_QUARTER_HOUR_DAYS:
      end_day = day + timedelta(days=MAX_QUARTER_HOUR_DAYS - 1)
    start = datetime(day.year, day.month, day.day, 12, tzinfo=UTC) - timedelta(days=1)
    end = datetime(end_day.year, end_day.month, end_day.day, 12, tzinfo=UTC) + timedelta(days=1)
    body = self._get(
        f'/sites/{site_id}/energy',
        {
            'resolution': 'QUARTER_HOUR',
            'from': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'to': end.strftime('%Y-%m-%dT%H:%M:%SZ'),
        },
    )
    return _parse_energy(body, local_day=day, local_end_day=end_day)


def build_authorize_url(
    client_id: str, external_id: str, authorize_url: str = DEFAULT_AUTHORIZE_URL
) -> str:
  """Build the SolarEdge Connect URL the site owner visits for OAuth consent."""
  return authorize_url + '?' + urlencode({'client_id': client_id, 'external_id': external_id})


def exchange_code(
    credentials,
    code: str,
    client_id: str | None = None,
    client_secret: str | None = None,
    token_url: str = DEFAULT_TOKEN_URL,
    session=None,
    now: datetime | None = None,
) -> None:
  """Exchange an authorization code for tokens and write them onto ``credentials``."""
  cid = client_id or getattr(credentials, 'client_id', None)
  csec = client_secret or getattr(credentials, 'client_secret', None)
  if not (cid and csec):
    raise SolarEdgeAuthError('Service-level SolarEdge OAuth credentials are not configured')
  http = session or requests
  try:
    r = http.post(
        token_url,
        json={
            'grant_type': 'authorization_code',
            'code': code,
            'client_id': cid,
            'client_secret': csec,
        },
        timeout=TIMEOUT,
    )
  except requests.RequestException as e:
    raise SolarEdgeTransientError(f'token endpoint unreachable: {type(e).__name__}') from e
  if r.status_code >= 500 or r.status_code == 429:
    raise SolarEdgeTransientError(f'token endpoint status {r.status_code}')
  if r.status_code != 200:
    detail = ''
    try:
      err = r.json()
      if isinstance(err, dict):
        code_name = str(err.get('error', '') or '')[:64]
        desc = str(err.get('error_description', '') or '')[:120]
        parts = [p for p in (code_name, desc) if p]
        if parts:
          detail = f': {" - ".join(parts)}'
    except Exception:  # pylint: disable=broad-except
      pass
    raise SolarEdgeAuthError(f'authorization code rejected ({r.status_code}{detail})')
  body = r.json()
  ts = now or datetime.now(UTC).replace(tzinfo=None)
  credentials.access_token = body['access_token']
  credentials.refresh_token = body.get('refresh_token')
  credentials.token_expires_at = ts + timedelta(seconds=int(body.get('expires_in', 3600)))


_TS_KEYS = ('date', 'time', 'timestamp', 'from', 'start')


def _parse_energy(body: dict, local_day: date | None = None, local_end_day: date | None = None) -> list:
  """Convert a V2 Measurements envelope into naive UTC kWh records."""
  if local_end_day is None:
    local_end_day = local_day
  divisor = 1000.0 if str(body.get('unit', '')).upper() in ('WH', 'WATT_HOURS') else 1.0
  results = []
  for v in body.get('values') or []:
    if v is None or v.get('value') is None:
      continue
    raw = next((v[k] for k in _TS_KEYS if v.get(k)), None)
    if raw is None:
      raise SolarEdgeError('unexpected SolarEdge energy value shape: no timestamp field')
    ts = datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    if local_day is not None and not (local_day <= ts.date() <= local_end_day):
      continue
    if ts.tzinfo is not None:
      ts = ts.astimezone(UTC).replace(tzinfo=None)
    results.append({'ts': ts, 'value': float(v['value']) / divisor})
  return results
