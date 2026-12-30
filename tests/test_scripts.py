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
"""Tests for repository quality, security, DDL, observability, and release scripts."""
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_script(*args: str, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess:
  return subprocess.run(
    [sys.executable, *args],
    cwd=str(cwd),
    capture_output=True,
    text=True,
    check=False,
  )


def test_repo_gate_scripts_pass():
  for script, extra in (
    ('scripts/version.py', ('check',)),
    ('scripts/check_config.py', ()),
    ('scripts/check_license.py', ()),
    ('scripts/check_third_party.py', ()),
    ('scripts/check_badges.py', ()),
    ('scripts/check_symlinks.py', ()),
    ('scripts/check_observability_config.py', ()),
  ):
    res = _run_script(script, *extra)
    assert res.returncode == 0, f'{script} failed:\n{res.stdout}\n{res.stderr}'


def test_version_show_and_changelog_module():
  res = _run_script('scripts/version.py', 'show')
  assert res.returncode == 0
  version = res.stdout.strip()
  assert version.count('.') == 2

  from scripts import changelog
  sample = f'## [{version}] - 2026-12-28\n- Added feature.\n'
  heading, body = changelog.section_for(sample, version)
  assert heading is not None
  assert not changelog.is_empty_body(body)


def test_ensure_env_secrets_idempotent(tmp_path):
  env_file = tmp_path / '.env'
  r1 = _run_script('scripts/ensure_env_secrets.py', '--env-file', str(env_file))
  assert r1.returncode == 0, r1.stderr
  assert (stat.S_IMODE(env_file.stat().st_mode) & 0o777) == 0o600
  first = env_file.read_text(encoding='utf-8')
  assert 'PAIKU_SECRET_KEY=' in first

  r2 = _run_script('scripts/ensure_env_secrets.py', '--env-file', str(env_file))
  assert r2.returncode == 0
  assert env_file.read_text(encoding='utf-8') == first


def test_apply_db_ddl_ordered_list_complete():
  from scripts.apply_db_ddl import DB_ROOT, ORDERED_DDL_FILES
  assert len(ORDERED_DDL_FILES) >= 20
  for rel in ORDERED_DDL_FILES:
    assert (DB_ROOT / rel).exists(), f'Missing DDL file: {rel}'


def test_secret_scan_passes_repo_and_catches_synthetic_leak(tmp_path):
  res = _run_script('scripts/run_secret_scan.py')
  assert res.returncode == 0, f'{res.stdout}\n{res.stderr}'

  if not shutil.which('gitleaks'):
    pytest.skip('gitleaks not on PATH')

  fake_repo = tmp_path / 'leak'
  fake_repo.mkdir()
  subprocess.run(['git', 'init'], cwd=str(fake_repo), check=True, stdout=subprocess.DEVNULL)
  # Construct non-example synthetic AWS-style key at runtime so this test file stays clean
  # and gitleaks' built-in doc-example allowlist does not suppress it.
  prefix = 'AKIA'
  fake_key = prefix + '2IOSFODNN7EXAMPL'
  (fake_repo / 'leak.txt').write_text(f'aws_access_key_id = "{fake_key}"\n', encoding='utf-8')
  scan = subprocess.run(
    ['gitleaks', 'detect', '--no-git', '--source', str(fake_repo), '--exit-code', '1'],
    capture_output=True,
    text=True,
    check=False,
  )
  assert scan.returncode != 0, 'Expected gitleaks to detect synthetic AWS key'


@pytest.mark.parametrize('compose_name', ['docker-compose.yml', 'docker-compose.prebuilt.yml'])
def test_worker_healthcheck_uses_proc_not_pgrep(compose_name, tmp_path):
  import yaml

  compose = yaml.safe_load((REPO_ROOT / compose_name).read_text(encoding='utf-8'))
  cmd = compose['services']['worker']['healthcheck']['test']
  assert isinstance(cmd, list) and len(cmd) >= 4
  joined = ' '.join(str(part) for part in cmd)
  assert 'pgrep' not in joined
  assert cmd[0] == 'CMD'
  assert cmd[1] == 'python'
  assert cmd[2] == '-c'
  snippet = cmd[3]
  assert '/proc' in snippet
  assert 'app.worker' in snippet
  assert 'getpid' in snippet

  fake_proc = tmp_path / 'proc'
  (fake_proc / '101').mkdir(parents=True)
  # Another process mentioning app.worker inside a -c string must not match.
  (fake_proc / '101' / 'cmdline').write_bytes(b'python\x00-c\x00print("app.worker")\x00')
  patched = snippet.replace('/proc', str(fake_proc))
  miss = subprocess.run([sys.executable, '-c', patched], capture_output=True, text=True, check=False)
  assert miss.returncode != 0, f'Expected non-zero when app.worker absent in {compose_name}'

  (fake_proc / '202').mkdir(parents=True)
  (fake_proc / '202' / 'cmdline').write_bytes(b'python\x00-m\x00app.worker\x00')
  hit = subprocess.run([sys.executable, '-c', patched], capture_output=True, text=True, check=False)
  assert hit.returncode == 0, f'Expected exit 0 when app.worker running in {compose_name}: {hit.stderr}'
