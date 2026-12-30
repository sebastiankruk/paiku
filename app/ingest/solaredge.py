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
import re
import time
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

BASE_URL = 'https://monitoringapi.solaredge.com/v2'
DEFAULT_TOKEN_URL = f'{BASE_URL}/oauth2/token'
DEFAULT_AUTHORIZE_URL = 'https://connect.solaredge.com/authorize'
REFRESH_MARGIN = timedelta(seconds=60)
TIMEOUT = 30
MAX_ATTEMPTS = 3
DEFAULT_DAILY_CALL_CAP = 300
MAX_QUARTER_HOUR_WINDOW = timedelta(hours=12)
DEFAULT_TIMEZONE = 'Europe/Warsaw'
MAX_ERROR_DETAIL_LEN = 160

_BEARER_RE = re.compile(r'Bearer\s+\S+', re.IGNORECASE)
_SECRET_KV_RE = re.compile(
  r'(authorization|x-api-key|api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret)'
  r'\s*[:=]\s*["\']?[^\s"\',;}]+["\']?',
  re.IGNORECASE,
)


def quarter_hour_chunks(
    day: date,
    end_day: date | None = None,
    timezone: str | ZoneInfo = DEFAULT_TIMEZONE,
) -> list[tuple[datetime, datetime]]:
  """Slice local calendar day bounds into contiguous UTC windows of at most 12 hours."""
  if isinstance(day, str):
    day = date.fromisoformat(day)
  if end_day is None:
    end_day = day
  elif isinstance(end_day, str):
    end_day = date.fromisoformat(end_day)
  if end_day < day:
    return []
  tz = timezone if isinstance(timezone, ZoneInfo) else ZoneInfo(timezone)
  start_utc = datetime(day.year, day.month, day.day, 0, 0, tzinfo=tz).astimezone(UTC)
  next_day = end_day + timedelta(days=1)
  end_utc = datetime(next_day.year, next_day.month, next_day.day, 0, 0, tzinfo=tz).astimezone(UTC)
  chunks: list[tuple[datetime, datetime]] = []
  cursor = start_utc
  while cursor < end_utc:
    chunk_end = min(cursor + MAX_QUARTER_HOUR_WINDOW, end_utc)
    chunks.append((cursor, chunk_end))
    cursor = chunk_end
  return chunks


def _extract_error_detail(response, secrets: tuple[str | None, ...] = ()) -> str:
  """Extract sanitized, bounded error details from a JSON error response."""
  try:
    data = response.json()
  except Exception:  # pylint: disable=broad-except
    return ''
  if not isinstance(data, dict):
    return ''

  title = str(data.get('title', '') or '').strip()
  detail = str(data.get('detail', '') or '').strip()
  error = str(data.get('error', '') or '').strip()
  error_desc = str(data.get('error_description', '') or '').strip()

  parts: list[str] = []
  if title and detail:
    parts.append(detail if title.lower() in detail.lower() else f'{title} - {detail}')
  elif detail or title:
    parts.append(detail or title)
  if error and error_desc:
    parts.append(error_desc if error.lower() in error_desc.lower() else f'{error} - {error_desc}')
  elif error or error_desc:
    parts.append(error or error_desc)

  text = re.sub(r'\s+', ' ', '; '.join(parts)).strip()
  if not text:
    return ''
  for secret in secrets:
    if secret and len(secret) >= 4:
      text = text.replace(secret, '[REDACTED]')
  text = _BEARER_RE.sub('Bearer [REDACTED]', text)
  text = _SECRET_KV_RE.sub(r'\1=[REDACTED]', text)
  return text[:MAX_ERROR_DETAIL_LEN]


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
      timezone: str | ZoneInfo = DEFAULT_TIMEZONE,
  ):
    self.credentials = credentials
    self.on_tokens_updated = on_tokens_updated
    self.session = session or requests.Session()
    self._sleep = sleep
    self.daily_call_cap = daily_call_cap
    self.client_id = client_id
    self.client_secret = client_secret
    self.token_url = token_url or DEFAULT_TOKEN_URL
    self.timezone: ZoneInfo = timezone if isinstance(timezone, ZoneInfo) else ZoneInfo(timezone)
    self.calls_made: int = 0

  def _active_secrets(self) -> tuple[str | None, ...]:
    c = self.credentials
    return (
      self.client_secret,
      getattr(c, 'client_secret', None),
      getattr(c, 'access_token', None),
      getattr(c, 'refresh_token', None),
      getattr(c, 'api_key', None),
    )

  def _format_error_detail(self, response) -> str:
    detail = _extract_error_detail(response, secrets=self._active_secrets())
    return f': {detail}' if detail else ''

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
    self._count_call()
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
      raise SolarEdgeAuthError(f'token refresh rejected ({r.status_code}){self._format_error_detail(r)}')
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
    self.calls_made += 1
    if self.on_tokens_updated:
      self.on_tokens_updated(c)

  def _get(self, path: str, params: dict | None = None) -> dict:
    refreshed = False
    last: SolarEdgeTransientError | None = None
    for attempt in range(MAX_ATTEMPTS):
      headers = self._headers()
      self._count_call()
      try:
        r = self.session.get(
            f'{BASE_URL}{path}', params=params, headers=headers, timeout=TIMEOUT
        )
      except requests.RequestException as e:
        last = SolarEdgeTransientError(f'request failed: {type(e).__name__}')
      else:
        if r.status_code == 401 and self.credentials.auth_mode == 'oauth' and not refreshed:
          refreshed = True
          self._access_token(force_refresh=True)
          continue
        if r.status_code in (401, 403, 410):
          raise SolarEdgeAuthError(f'SolarEdge rejected request ({r.status_code}){self._format_error_detail(r)}')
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
          raise SolarEdgeError(f'SolarEdge status {r.status_code}{self._format_error_detail(r)}')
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

  def estimate_energy_15min_calls(
      self,
      day: date,
      end_day: date | None = None,
      timezone: str | ZoneInfo | None = None,
  ) -> int:
    """Return the number of <= 12h QUARTER_HOUR requests needed for ``[day, end_day]``."""
    return len(quarter_hour_chunks(day, end_day, timezone or self.timezone))

  def get_energy_15min(
      self,
      site_id,
      day: date,
      end_day: date | None = None,
      timezone: str | ZoneInfo | None = None,
  ) -> list:
    """Return deduplicated, chronologically sorted ``[{'ts': naive UTC datetime, 'value': kWh}]``."""
    if isinstance(day, str):
      day = date.fromisoformat(day)
    if end_day is None:
      end_day = day
    elif isinstance(end_day, str):
      end_day = date.fromisoformat(end_day)
    tz = (
      timezone
      if isinstance(timezone, ZoneInfo)
      else ZoneInfo(timezone) if timezone is not None else self.timezone
    )
    deduped: dict[datetime, float] = {}
    for chunk_start, chunk_end in quarter_hour_chunks(day, end_day, tz):
      body = self._get(
          f'/sites/{site_id}/energy',
          {
              'resolution': 'QUARTER_HOUR',
              'from': chunk_start.strftime('%Y-%m-%dT%H:%M:%SZ'),
              'to': chunk_end.strftime('%Y-%m-%dT%H:%M:%SZ'),
          },
      )
      for sample in _parse_energy(body, local_day=day, local_end_day=end_day, tz=tz):
        deduped[sample['ts']] = sample['value']
    return [{'ts': ts, 'value': deduped[ts]} for ts in sorted(deduped)]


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
    sanitized = _extract_error_detail(r, secrets=(csec, code))
    detail = f': {sanitized}' if sanitized else ''
    raise SolarEdgeAuthError(f'authorization code rejected ({r.status_code}{detail})')
  body = r.json()
  ts = now or datetime.now(UTC).replace(tzinfo=None)
  credentials.access_token = body['access_token']
  credentials.refresh_token = body.get('refresh_token')
  credentials.token_expires_at = ts + timedelta(seconds=int(body.get('expires_in', 3600)))


_TS_KEYS = ('date', 'time', 'timestamp', 'from', 'start')


def _parse_energy(
    body: dict,
    local_day: date | None = None,
    local_end_day: date | None = None,
    tz: ZoneInfo | None = None,
) -> list:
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
    if local_day is not None:
      sample_day = ts.astimezone(tz).date() if (ts.tzinfo is not None and tz is not None) else ts.date()
      if not (local_day <= sample_day <= local_end_day):
        continue
    if ts.tzinfo is not None:
      ts = ts.astimezone(UTC).replace(tzinfo=None)
    results.append({'ts': ts, 'value': float(v['value']) / divisor})
  return results
