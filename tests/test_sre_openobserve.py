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
"""Tests for the paiku-sre-expert skill and its OpenObserve diagnostic CLI."""
from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / '.agents' / 'skills' / 'paiku-sre-expert'
SCRIPT_PATH = SKILL_DIR / 'scripts' / 'query_openobserve.py'


def _load_helper():
  spec = importlib.util.spec_from_file_location('paiku_query_openobserve', SCRIPT_PATH)
  assert spec is not None and spec.loader is not None
  mod = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(mod)
  return mod


def test_sre_skill_exists_and_reachable_via_symlinks():
  skill_file = SKILL_DIR / 'SKILL.md'
  assert skill_file.is_file()
  text = skill_file.read_text(encoding='utf-8')
  assert 'name: paiku-sre-expert' in text
  assert 'license: AGPL-3.0-or-later' in text
  assert 'query_openobserve.py' in text

  canonical_inode = skill_file.stat().st_ino
  for tool_dir in ('.agent', '.gemini', '.claude', '.github', '.opencode'):
    linked = REPO_ROOT / tool_dir / 'skills' / 'paiku-sre-expert' / 'SKILL.md'
    assert linked.exists(), f'Skill not reachable via {tool_dir}'
    assert linked.stat().st_ino == canonical_inode


def test_resolve_connection_reads_only_openobserve_keys_from_env_file(tmp_path):
  mod = _load_helper()
  env_file = tmp_path / '.env'
  env_file.write_text(
    '\n'.join([
      'PAIKU_SECRET_KEY=should_not_be_loaded',
      'OPENOBSERVE_HOST_PORT=5099',
      'OPENOBSERVE_ROOT_USER=ops@paiku.local',
      'OPENOBSERVE_ROOT_PASSWORD=SyntheticPass#1234',
    ]) + '\n',
    encoding='utf-8',
  )

  loaded = mod.load_openobserve_env(env_file)
  assert 'PAIKU_SECRET_KEY' not in loaded
  assert loaded['OPENOBSERVE_HOST_PORT'] == '5099'

  base_url, auth = mod.resolve_connection(env_file=env_file, environ={})
  assert base_url == 'http://127.0.0.1:5099'
  expected = base64.b64encode(b'ops@paiku.local:SyntheticPass#1234').decode('ascii')
  assert auth == expected


def test_build_search_sql_and_readonly_guard():
  mod = _load_helper()
  sql = mod.build_search_sql(
    'default',
    level='error',
    contains="can't connect",
    trace_id='abc123',
  )
  assert sql.startswith('SELECT * FROM "default" WHERE ')
  assert "UPPER(level) = 'ERROR'" in sql
  assert "str_match_ignore_case(message, 'can''t connect')" in sql
  assert "(trace_id = 'abc123' OR traceId = 'abc123')" in sql

  with pytest.raises(ValueError):
    mod.validate_stream_name('default; DROP TABLE logs')
  with pytest.raises(ValueError):
    mod.validate_readonly_sql('DELETE FROM default')


def test_cli_health_streams_errors_and_trace_mocked(capsys, tmp_path):
  mod = _load_helper()
  env_file = tmp_path / '.env'
  token = base64.b64encode(b'admin@paiku.local:SyntheticTestPass!1').decode('ascii')
  env_file.write_text(f'OPENOBSERVE_BASIC_AUTH={token}\n', encoding='utf-8')

  def fake_http(url, *, method='GET', basic_auth=None, payload=None, timeout=10.0):
    if url.endswith('/healthz'):
      return 200, {'status': 'ok'}
    if '/streams' in url:
      assert basic_auth == token
      return 200, {'list': [{'name': 'default', 'stream_type': 'logs', 'stats': {'doc_num': 42, 'storage_size': 1.25}}]}
    if '/_search' in url:
      assert method == 'POST'
      assert basic_auth == token
      assert payload is not None and payload['query']['sql'].startswith('SELECT ')
      return 200, {
        'total': 1,
        'took': 7,
        'hits': [{
          '_timestamp': 1_767_000_000_000_000,
          'level': 'ERROR',
          'logger': 'app.worker',
          'trace_id': 'deadbeef',
          'message': 'Worker sync cycle failed',
        }],
      }
    raise AssertionError(f'Unexpected URL: {url}')

  with patch.object(mod, 'http_json_request', side_effect=fake_http):
    assert mod.main(['--env-file', str(env_file), 'health']) == 0
    out = capsys.readouterr().out
    assert 'HTTP 200' in out
    assert token not in out

    assert mod.main(['--env-file', str(env_file), 'streams']) == 0
    out = capsys.readouterr().out
    assert 'default' in out and '42' in out
    assert token not in out

    assert mod.main(['--env-file', str(env_file), 'errors', '--minutes', '30']) == 0
    out = capsys.readouterr().out
    assert 'Worker sync cycle failed' in out
    assert 'trace=deadbeef' in out
    assert token not in out

    assert mod.main(['--env-file', str(env_file), '--json', 'trace', '--trace-id', 'deadbeef']) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed['traces']['total'] == 1
    assert parsed['logs']['total'] == 1
