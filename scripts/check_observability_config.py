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
"""Verify OpenTelemetry Collector YAML configs parse cleanly and contain no literals."""
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR_FILES = (
  REPO_ROOT / 'deploy' / 'otel-collector-local.yaml',
  REPO_ROOT / 'deploy' / 'otel-collector-prod.yaml',
)
ENV_SUBST = re.compile(r'\$\{(?:env:)?[A-Z0-9_]+\}')


def check_file(path: Path) -> list[str]:
  problems: list[str] = []
  if not path.exists():
    return [f'{path.relative_to(REPO_ROOT)}: missing']
  raw = path.read_text(encoding='utf-8')
  try:
    data = yaml.safe_load(raw)
  except yaml.YAMLError as err:
    return [f'{path.relative_to(REPO_ROOT)}: invalid YAML: {err}']
  if not isinstance(data, dict) or 'service' not in data or 'exporters' not in data:
    problems.append(f'{path.relative_to(REPO_ROOT)}: missing service/exporters sections')
    return problems
  auth_hdr = (
    data.get('exporters', {})
    .get('otlphttp/openobserve', {})
    .get('headers', {})
    .get('Authorization', '')
  )
  if not auth_hdr or not ENV_SUBST.search(str(auth_hdr)):
    problems.append(f'{path.relative_to(REPO_ROOT)}: Authorization header must use env substitution')
  pg_pw = data.get('receivers', {}).get('postgresql', {}).get('password')
  if pg_pw is not None and not ENV_SUBST.search(str(pg_pw)):
    problems.append(f'{path.relative_to(REPO_ROOT)}: postgresql.password must use env substitution')
  return problems


def main() -> int:
  problems: list[str] = []
  for f in COLLECTOR_FILES:
    problems.extend(check_file(f))
  if problems:
    for p in problems:
      print(f'FAIL: {p}', file=sys.stderr)
    return 1
  print(f'OK: {len(COLLECTOR_FILES)} OpenTelemetry Collector configs are valid and credential-free.')
  return 0


if __name__ == '__main__':
  sys.exit(main())
