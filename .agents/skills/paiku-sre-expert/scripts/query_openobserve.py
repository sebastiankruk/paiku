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
"""Read-only OpenObserve diagnostic helper for Paiku SRE triage.

Queries OpenObserve's HTTP API (`/healthz`, `/api/<org>/streams`, `/api/<org>/_search`)
using only the Python standard library. Reads OpenObserve credentials from environment
variables or `--env-file` without ever printing credentials, passwords, or auth headers.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STREAM_NAME_RE = re.compile(r'^[A-Za-z0-9_.-]+$')
ALLOWED_ENV_KEYS = frozenset({
  'OPENOBSERVE_BASIC_AUTH',
  'OPENOBSERVE_ROOT_USER',
  'OPENOBSERVE_ROOT_PASSWORD',
  'OPENOBSERVE_HOST_PORT',
  'OPENOBSERVE_URL',
})


def _strip_quotes(value: str | None) -> str:
  if not value:
    return ''
  cleaned = value.strip()
  if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
    return cleaned[1:-1]
  return cleaned


def load_openobserve_env(env_file: Path | None) -> dict[str, str]:
  """Read only OpenObserve connection keys from an optional `.env` file."""
  values: dict[str, str] = {}
  if env_file is not None and env_file.is_file():
    for raw_line in env_file.read_text(encoding='utf-8').splitlines():
      line = raw_line.strip()
      if not line or line.startswith('#') or '=' not in line:
        continue
      if line.startswith('export '):
        line = line[len('export '):].strip()
      key, val = line.split('=', 1)
      key = key.strip()
      if key in ALLOWED_ENV_KEYS:
        values[key] = _strip_quotes(val)
  return values


def resolve_connection(
  url_override: str | None = None,
  env_file: Path | None = None,
  environ: dict[str, str] | None = None,
) -> tuple[str, str | None]:
  """Resolve `(base_url, basic_auth_b64)` without logging or returning raw secrets."""
  env = os.environ if environ is None else environ
  file_vals = load_openobserve_env(env_file)

  def _get(key: str) -> str:
    return _strip_quotes(env.get(key)) or file_vals.get(key, '')

  if url_override:
    base_url = url_override.rstrip('/')
  elif _get('OPENOBSERVE_URL'):
    base_url = _get('OPENOBSERVE_URL').rstrip('/')
  else:
    port = _get('OPENOBSERVE_HOST_PORT') or '5085'
    base_url = f'http://127.0.0.1:{port}'

  basic_auth = _get('OPENOBSERVE_BASIC_AUTH')
  if not basic_auth:
    user = _get('OPENOBSERVE_ROOT_USER')
    password = _get('OPENOBSERVE_ROOT_PASSWORD')
    if user and password:
      basic_auth = base64.b64encode(f'{user}:{password}'.encode()).decode('ascii')

  return base_url, (basic_auth or None)


def validate_stream_name(stream: str) -> str:
  """Ensure stream identifiers contain only safe characters."""
  if not STREAM_NAME_RE.match(stream):
    raise ValueError(f'Invalid stream name: {stream!r}')
  return stream


def validate_readonly_sql(sql: str) -> str:
  """Ensure user-supplied OpenObserve queries are read-only SELECT statements."""
  cleaned = sql.strip()
  if not cleaned.upper().startswith('SELECT '):
    raise ValueError('Only read-only SELECT queries are permitted.')
  return cleaned


def _sql_quote(value: str) -> str:
  return "'" + value.replace("'", "''") + "'"


def build_search_sql(
  stream: str,
  level: str | None = None,
  contains: str | None = None,
  trace_id: str | None = None,
  extra_where: str | None = None,
) -> str:
  """Construct a safe read-only OpenObserve SQL query for a stream."""
  safe_stream = validate_stream_name(stream)
  clauses: list[str] = []
  if level:
    clauses.append(f'UPPER(level) = {_sql_quote(level.upper())}')
  if contains:
    clauses.append(f"str_match_ignore_case(message, {_sql_quote(contains)})")
  if trace_id:
    quoted = _sql_quote(trace_id)
    clauses.append(f'(trace_id = {quoted} OR traceId = {quoted})')
  if extra_where:
    clauses.append(f'({extra_where})')

  where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ''
  return f'SELECT * FROM "{safe_stream}"{where_sql} ORDER BY _timestamp DESC'


def compute_time_window_us(
  minutes: int = 60,
  start_us: int | None = None,
  end_us: int | None = None,
  now_us: int | None = None,
) -> tuple[int, int]:
  """Return `(start_time_us, end_time_us)` in Unix epoch microseconds."""
  resolved_end = end_us if end_us is not None else (now_us if now_us is not None else int(time.time() * 1_000_000))
  resolved_start = start_us if start_us is not None else resolved_end - max(1, minutes) * 60 * 1_000_000
  if resolved_start >= resolved_end:
    raise ValueError('start_us must be strictly less than end_us.')
  return resolved_start, resolved_end


def http_json_request(
  url: str,
  *,
  method: str = 'GET',
  basic_auth: str | None = None,
  payload: dict[str, Any] | None = None,
  timeout: float = 10.0,
) -> tuple[int, Any]:
  """Execute an HTTP JSON request and return `(status_code, decoded_body)`."""
  headers = {'Accept': 'application/json'}
  body: bytes | None = None
  if basic_auth:
    headers['Authorization'] = f'Basic {basic_auth}'
  if payload is not None:
    headers['Content-Type'] = 'application/json'
    body = json.dumps(payload).encode('utf-8')

  req = urllib.request.Request(url, data=body, headers=headers, method=method)
  try:
    with urllib.request.urlopen(req, timeout=timeout) as resp:
      raw = resp.read().decode('utf-8', errors='replace')
      try:
        return resp.status, json.loads(raw) if raw else {}
      except json.JSONDecodeError:
        return resp.status, {'raw': raw}
  except urllib.error.HTTPError as err:
    raw = err.read().decode('utf-8', errors='replace') if err.fp else ''
    detail = raw[:300]
    raise RuntimeError(f'OpenObserve returned HTTP {err.code} for {url}: {detail}') from None
  except urllib.error.URLError as err:
    raise RuntimeError(f'Cannot reach OpenObserve at {url}: {err.reason}') from None


def _format_ts(raw_ts: Any) -> str:
  if isinstance(raw_ts, (int, float)) and raw_ts > 0:
    # OpenObserve `_timestamp` is in microseconds.
    seconds = raw_ts / 1_000_000 if raw_ts > 1_000_000_000_000 else raw_ts
    return datetime.fromtimestamp(seconds, tz=UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
  return str(raw_ts or '-')


def _print_hits(data: dict[str, Any], as_json: bool) -> None:
  if as_json:
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return
  hits = data.get('hits') or []
  total = data.get('total', len(hits))
  took = data.get('took', '?')
  print(f'Total: {total} (showing {len(hits)}, took {took} ms)')
  for hit in hits:
    ts = _format_ts(hit.get('_timestamp') or hit.get('timestamp'))
    level = hit.get('level') or hit.get('status') or hit.get('severity_text') or '-'
    src = hit.get('logger') or hit.get('service_name') or hit.get('operation_name') or '-'
    trace_id = hit.get('trace_id') or hit.get('traceId') or ''
    msg = hit.get('message') or hit.get('request_uri') or hit.get('exception') or json.dumps(hit, ensure_ascii=False)
    trace_part = f' trace={trace_id}' if trace_id else ''
    print(f'{ts} [{level}] {src}{trace_part}: {str(msg)[:300]}')


def _require_auth(basic_auth: str | None) -> str:
  if not basic_auth:
    raise RuntimeError(
      'OpenObserve credentials not found. Set OPENOBSERVE_BASIC_AUTH (or OPENOBSERVE_ROOT_USER '
      'and OPENOBSERVE_ROOT_PASSWORD) or pass --env-file <path-to-.env>.'
    )
  return basic_auth


def cmd_health(args: argparse.Namespace, base_url: str, _basic_auth: str | None) -> int:
  status, data = http_json_request(f'{base_url}/healthz', timeout=args.timeout)
  if args.json:
    print(json.dumps({'status_code': status, 'body': data}, indent=2))
  else:
    print(f'OK: OpenObserve {base_url}/healthz -> HTTP {status} ({data})')
  return 0 if status == 200 else 1


def cmd_streams(args: argparse.Namespace, base_url: str, basic_auth: str | None) -> int:
  auth = _require_auth(basic_auth)
  query = f'?type={urllib.parse.quote(args.type)}' if args.type else ''
  url = f'{base_url}/api/{urllib.parse.quote(args.org)}/streams{query}'
  _, data = http_json_request(url, basic_auth=auth, timeout=args.timeout)
  if args.json:
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0
  items = data.get('list', []) if isinstance(data, dict) else []
  if not items:
    print(f'No streams found in org "{args.org}".')
    return 0
  print(f'{"STREAM":<36} {"TYPE":<10} {"DOCS":>12} {"STORAGE_MB":>12}')
  for item in items:
    stats = item.get('stats') or {}
    docs = stats.get('doc_num', 0)
    size_mb = float(stats.get('storage_size', 0.0) or 0.0)
    print(f'{item.get("name", "?"):<36} {item.get("stream_type", "?"):<10} {docs:>12} {size_mb:>12.2f}')
  return 0


def _run_search(
  base_url: str,
  auth: str,
  org: str,
  stream_type: str,
  sql: str,
  start_us: int,
  end_us: int,
  size: int,
  offset: int,
  timeout: float,
) -> dict[str, Any]:
  url = f'{base_url}/api/{urllib.parse.quote(org)}/_search?type={urllib.parse.quote(stream_type)}'
  payload = {
    'query': {
      'sql': validate_readonly_sql(sql),
      'start_time': start_us,
      'end_time': end_us,
      'from': offset,
      'size': size,
    },
  }
  _, data = http_json_request(url, method='POST', basic_auth=auth, payload=payload, timeout=timeout)
  return data if isinstance(data, dict) else {'hits': []}


def cmd_search(args: argparse.Namespace, base_url: str, basic_auth: str | None) -> int:
  auth = _require_auth(basic_auth)
  start_us, end_us = compute_time_window_us(
    minutes=args.minutes, start_us=args.start_us, end_us=args.end_us,
  )
  sql = (
    validate_readonly_sql(args.sql)
    if args.sql
    else build_search_sql(
      args.stream,
      level=args.level,
      contains=args.contains,
      trace_id=args.trace_id,
    )
  )
  data = _run_search(
    base_url, auth, args.org, args.type, sql, start_us, end_us, args.size, args.offset, args.timeout,
  )
  _print_hits(data, args.json)
  return 0


def cmd_errors(args: argparse.Namespace, base_url: str, basic_auth: str | None) -> int:
  auth = _require_auth(basic_auth)
  start_us, end_us = compute_time_window_us(minutes=args.minutes)
  where = 'status >= 500' if args.nginx else "UPPER(level) IN ('ERROR', 'CRITICAL', 'FATAL')"
  sql = build_search_sql(args.stream, extra_where=where)
  data = _run_search(
    base_url, auth, args.org, 'logs', sql, start_us, end_us, args.size, 0, args.timeout,
  )
  _print_hits(data, args.json)
  return 0


def cmd_trace(args: argparse.Namespace, base_url: str, basic_auth: str | None) -> int:
  auth = _require_auth(basic_auth)
  start_us, end_us = compute_time_window_us(minutes=args.minutes)
  trace_sql = build_search_sql(args.traces_stream, trace_id=args.trace_id)
  log_sql = build_search_sql(args.logs_stream, trace_id=args.trace_id)
  traces_data = _run_search(
    base_url, auth, args.org, 'traces', trace_sql, start_us, end_us, args.size, 0, args.timeout,
  )
  logs_data = _run_search(
    base_url, auth, args.org, 'logs', log_sql, start_us, end_us, args.size, 0, args.timeout,
  )
  if args.json:
    print(json.dumps({'traces': traces_data, 'logs': logs_data}, indent=2, ensure_ascii=False))
    return 0
  print('=== Spans (traces) ===')
  _print_hits(traces_data, as_json=False)
  print('\n=== Correlated Logs ===')
  _print_hits(logs_data, as_json=False)
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
    prog='query_openobserve.py',
    description='Read-only OpenObserve diagnostic helper for Paiku SRE triage.',
  )
  parser.add_argument('--url', default=None, help='OpenObserve base URL (default: http://127.0.0.1:${OPENOBSERVE_HOST_PORT:-5085})')
  parser.add_argument('--env-file', type=Path, default=Path('.env'), help='Path to .env file for OpenObserve auth (default: .env)')
  parser.add_argument('--org', default='default', help='OpenObserve organization (default: default)')
  parser.add_argument('--timeout', type=float, default=10.0, help='HTTP timeout in seconds (default: 10)')
  parser.add_argument('--json', action='store_true', help='Emit raw JSON output')

  sub = parser.add_subparsers(dest='command', required=True)

  p_health = sub.add_parser('health', help='Check OpenObserve /healthz endpoint')
  p_health.set_defaults(handler=cmd_health)

  p_streams = sub.add_parser('streams', help='List OpenObserve streams')
  p_streams.add_argument('--type', choices=['logs', 'metrics', 'traces'], default=None)
  p_streams.set_defaults(handler=cmd_streams)

  p_search = sub.add_parser('search', help='Run a read-only SQL search against OpenObserve')
  p_search.add_argument('--type', choices=['logs', 'metrics', 'traces'], default='logs')
  p_search.add_argument('--stream', default='default', help='Stream name (default: default)')
  p_search.add_argument('--sql', default=None, help='Explicit read-only SELECT SQL query')
  p_search.add_argument('--level', default=None, help='Filter log level (e.g. ERROR, WARNING)')
  p_search.add_argument('--contains', default=None, help='Case-insensitive substring match on message')
  p_search.add_argument('--trace-id', default=None, help='Filter by trace_id / traceId')
  p_search.add_argument('--minutes', type=int, default=60, help='Lookback window in minutes (default: 60)')
  p_search.add_argument('--start-us', type=int, default=None, help='Explicit window start (epoch microseconds)')
  p_search.add_argument('--end-us', type=int, default=None, help='Explicit window end (epoch microseconds)')
  p_search.add_argument('--size', type=int, default=50, help='Max records to return (default: 50)')
  p_search.add_argument('--offset', type=int, default=0, help='Pagination offset (default: 0)')
  p_search.set_defaults(handler=cmd_search)

  p_err = sub.add_parser('errors', help='Fetch recent ERROR/CRITICAL logs or nginx 5xx records')
  p_err.add_argument('--stream', default='default', help='Log stream name (default: default)')
  p_err.add_argument('--nginx', action='store_true', help='Query numeric HTTP status >= 500 instead of log level')
  p_err.add_argument('--minutes', type=int, default=60, help='Lookback window in minutes (default: 60)')
  p_err.add_argument('--size', type=int, default=50, help='Max records to return (default: 50)')
  p_err.set_defaults(handler=cmd_errors)

  p_trace = sub.add_parser('trace', help='Correlate spans and JSON logs for a trace_id')
  p_trace.add_argument('--trace-id', required=True, help='OpenTelemetry trace_id to inspect')
  p_trace.add_argument('--traces-stream', default='default', help='Trace stream name (default: default)')
  p_trace.add_argument('--logs-stream', default='default', help='Log stream name (default: default)')
  p_trace.add_argument('--minutes', type=int, default=120, help='Lookback window in minutes (default: 120)')
  p_trace.add_argument('--size', type=int, default=100, help='Max records per stream (default: 100)')
  p_trace.set_defaults(handler=cmd_trace)

  return parser


def main(argv: list[str] | None = None) -> int:
  parser = build_parser()
  args = parser.parse_args(argv)
  base_url, basic_auth = resolve_connection(url_override=args.url, env_file=args.env_file)
  try:
    return int(args.handler(args, base_url, basic_auth))
  except (RuntimeError, ValueError) as exc:
    print(f'ERROR: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
  raise SystemExit(main())
