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
"""Pre-sync and deployment readiness checks (`paikupresync`)."""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from paiku_cli.env_ops import REQUIRED_SECRETS, parse_env_file


def check_instance(instance_dir: Path, env_file: Path | None = None, probe_url: str | None = None) -> tuple[list[str], list[str]]:
  """Return ``(errors, warnings)`` for a Paiku deployment directory."""
  errors: list[str] = []
  warnings: list[str] = []
  target_env = env_file or (instance_dir / '.env')

  if not target_env.exists():
    errors.append(f'Missing environment file: {target_env}')
    env_data: dict[str, str] = {}
  else:
    mode = stat.S_IMODE(os.stat(target_env).st_mode)
    if mode & 0o077:
      warnings.append(f'Permissive .env mode ({oct(mode)}); recommended 0600.')
    _, env_data = parse_env_file(target_env)
    for key in REQUIRED_SECRETS:
      val = env_data.get(key, '')
      if len(val) < 16 or any(p in val.lower() for p in ('change_me', 'changeme', 'placeholder')):
        errors.append(f'Secret {key} is missing, too short, or placeholder.')

  if not shutil.which('docker'):
    warnings.append('docker binary not found on PATH.')
  else:
    res = subprocess.run(['docker', 'info'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if res.returncode != 0:
      warnings.append('Docker daemon unreachable.')

  if not (instance_dir / 'docker-compose.prebuilt.yml').exists() and not (instance_dir / 'docker-compose.yml').exists():
    errors.append(f'No docker-compose file found in {instance_dir}')

  url = (probe_url or env_data.get('PUBLIC_URL') or '').rstrip('/')
  if url:
    health_url = f'{url}/healthz'
    try:
      with urllib.request.urlopen(health_url, timeout=3) as resp:
        if resp.status != 200:
          warnings.append(f'{health_url} returned HTTP {resp.status}')
    except (urllib.error.URLError, OSError, TimeoutError):
      warnings.append(f'{health_url} unreachable (instance may be stopped).')

  return errors, warnings


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(prog='paikupresync', description='Validate a Paiku deployment before sync/upgrade.')
  parser.add_argument('--dir', '-C', type=Path, default=Path('.'))
  parser.add_argument('--env-file', type=Path, default=None)
  parser.add_argument('--url', default=None, help='Override health probe base URL')
  args = parser.parse_args(argv)

  errors, warnings = check_instance(args.dir.resolve(), env_file=args.env_file, probe_url=args.url)
  for w in warnings:
    print(f'WARN: {w}')
  if errors:
    for e in errors:
      print(f'ERROR: {e}', file=sys.stderr)
    return 2
  print('OK: paikupresync checks passed.')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
