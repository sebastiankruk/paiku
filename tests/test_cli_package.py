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
"""Unit tests for the standalone stdlib-only paiku_cli package."""
import stat
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from paiku_cli import __version__
from paiku_cli.compose_ops import run_compose
from paiku_cli.env_ops import configure_env, mask_secret, parse_env_file
from paiku_cli.main import main
from paiku_cli.presync import check_instance


def test_configure_env_generates_0600_and_preserves_existing(tmp_path):
  env_file = tmp_path / '.env'
  first = configure_env(
    env_file,
    public_url='http://127.0.0.1:8085',
    web_port=8085,
    postgres_port=5435,
    openobserve_port=5085,
  )
  assert (stat.S_IMODE(env_file.stat().st_mode) & 0o777) == 0o600
  assert len(first['PAIKU_SECRET_KEY']) >= 32
  assert first['PAIKU_POSTGRES_PASSWORD'] in first['PAIKU_DB_URL']
  assert first['PUBLIC_URL'] == 'http://127.0.0.1:8085/'
  assert mask_secret(first['PAIKU_SECRET_KEY']) != first['PAIKU_SECRET_KEY']

  # Re-running preserves existing secrets
  second = configure_env(env_file)
  assert second['PAIKU_SECRET_KEY'] == first['PAIKU_SECRET_KEY']
  assert second['PAIKU_POSTGRES_PASSWORD'] == first['PAIKU_POSTGRES_PASSWORD']

  # Rotate changes secrets
  rotated = configure_env(env_file, rotate_secrets=True)
  assert rotated['PAIKU_SECRET_KEY'] != first['PAIKU_SECRET_KEY']


def test_cli_install_doctor_and_version(tmp_path, capsys):
  assert main(['version']) == 0
  assert capsys.readouterr().out.strip() == __version__

  assert main(['install', '--dir', str(tmp_path), '--non-interactive']) == 0
  _, data = parse_env_file(tmp_path / '.env')
  assert 'PAIKU_SECRET_KEY' in data

  # Create a compose file so presync passes
  (tmp_path / 'docker-compose.prebuilt.yml').write_text('services: {}\n', encoding='utf-8')
  errors, _warnings = check_instance(tmp_path)
  assert errors == []

  assert main(['doctor', '--dir', str(tmp_path)]) == 0


def test_compose_ops_builds_command(tmp_path):
  (tmp_path / 'docker-compose.prebuilt.yml').write_text('services: {}\n', encoding='utf-8')
  (tmp_path / '.env').write_text('WEB_PORT=8085\n', encoding='utf-8')
  with patch('paiku_cli.compose_ops.subprocess.run', return_value=MagicMock(returncode=0)) as mock_run:
    rc = run_compose(tmp_path, ['ps'])
  assert rc == 0
  called_cmd = mock_run.call_args.args[0]
  assert 'compose' in called_cmd
  assert 'ps' in called_cmd


def test_pyz_install_stages_bundled_templates(tmp_path):
  """Running the built paiku.pyz zipapp must extract bundled templates without overwriting .env."""
  repo_root = Path(__file__).resolve().parent.parent
  out_dir = tmp_path / 'cli_out'
  target_dir = tmp_path / 'instance'
  subprocess.run(
    [sys.executable, str(repo_root / 'scripts' / 'build_cli_package.py'), '--out-dir', str(out_dir)],
    check=True,
  )
  pyz = out_dir / 'paiku.pyz'
  res = subprocess.run(
    [sys.executable, str(pyz), 'install', '--dir', str(target_dir), '--non-interactive'],
    capture_output=True, text=True, check=False,
  )
  assert res.returncode == 0, res.stderr
  for rel in (
    '.env',
    'docker-compose.prebuilt.yml',
    'docker-compose.monitoring.yml',
    'docker-compose.yml',
    'paiku.toml',
    'deploy/nginx.conf',
    'deploy/otel-collector-local.yaml',
  ):
    assert (target_dir / rel).is_file(), f'missing staged template: {rel}'
