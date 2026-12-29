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
"""Ensure required secrets exist in a Paiku .env file (mode 0600, atomic write)."""
import argparse
import base64
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path


def strip_quotes(val: str | None) -> str:
  if not val:
    return ''
  s = val.strip()
  if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
    return s[1:-1]
  return s


def is_placeholder_or_empty(val: str | None, min_len: int = 16) -> bool:
  cleaned = strip_quotes(val)
  if len(cleaned) < min_len:
    return True
  low = cleaned.lower()
  return any(p in low for p in ('change_me', 'changeme', 'placeholder', 'todo'))


def generate_openobserve_password(length: int = 36) -> str:
  """Generate password satisfying OpenObserve complexity rules (all 4 classes)."""
  low = 'abcdefghijklmnopqrstuvwxyz'
  up = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  dig = '0123456789'
  spec = '-_@#%+=:,.'
  alphabet = low + up + dig + spec
  chars = [secrets.choice(low), secrets.choice(up), secrets.choice(dig), secrets.choice(spec)]
  chars.extend(secrets.choice(alphabet) for _ in range(max(16, length) - len(chars)))
  secrets.SystemRandom().shuffle(chars)
  return ''.join(chars)


def parse_env(path: Path) -> tuple[list[str], dict[str, str]]:
  if not path.exists():
    return [], {}
  lines = path.read_text(encoding='utf-8').splitlines()
  data: dict[str, str] = {}
  for line in lines:
    s = line.strip()
    if not s or s.startswith('#') or '=' not in s:
      continue
    k, v = s.split('=', 1)
    data[k.strip()] = strip_quotes(v)
  return lines, data


def set_env_line(lines: list[str], key: str, value: str) -> list[str]:
  pat = re.compile(rf'^\s*(?:export\s+)?{re.escape(key)}\s*=')
  out: list[str] = []
  updated = False
  line = f'{key}={value}'
  for existing in lines:
    if pat.match(existing):
      out.append(line)
      updated = True
    else:
      out.append(existing)
  if not updated:
    if out and out[-1].strip():
      out.append('')
    out.append(line)
  return out


def ensure_secrets(env_path: Path) -> dict[str, str]:
  lines, cur = parse_env(env_path)
  changed = False

  for key, generator, min_len in (
    ('PAIKU_SECRET_KEY', lambda: secrets.token_hex(32), 32),
    ('PAIKU_SECURITY_PASSWORD_SALT', lambda: secrets.token_hex(32), 32),
    ('PAIKU_POSTGRES_PASSWORD', lambda: secrets.token_hex(24), 24),
  ):
    if is_placeholder_or_empty(cur.get(key), min_len):
      val = generator()
      lines = set_env_line(lines, key, val)
      cur[key] = val
      changed = True

  pg_pw = cur['PAIKU_POSTGRES_PASSWORD']
  db_url = cur.get('PAIKU_DB_URL', '')
  if not db_url or 'CHANGE_ME' in db_url:
    db_url = f'postgresql://pvuser:{pg_pw}@postgres:5432/pvstats'
    lines = set_env_line(lines, 'PAIKU_DB_URL', db_url)
    cur['PAIKU_DB_URL'] = db_url
    changed = True

  oo_user = cur.get('OPENOBSERVE_ROOT_USER') or 'admin@paiku.local'
  if 'OPENOBSERVE_ROOT_USER' not in cur or not cur['OPENOBSERVE_ROOT_USER']:
    lines = set_env_line(lines, 'OPENOBSERVE_ROOT_USER', oo_user)
    cur['OPENOBSERVE_ROOT_USER'] = oo_user
    changed = True

  oo_pw = cur.get('OPENOBSERVE_ROOT_PASSWORD')
  if is_placeholder_or_empty(oo_pw, 16):
    oo_pw = generate_openobserve_password()
    lines = set_env_line(lines, 'OPENOBSERVE_ROOT_PASSWORD', oo_pw)
    cur['OPENOBSERVE_ROOT_PASSWORD'] = oo_pw
    changed = True

  expected_basic = base64.b64encode(f'{oo_user}:{oo_pw}'.encode()).decode('ascii')
  if cur.get('OPENOBSERVE_BASIC_AUTH') != expected_basic:
    lines = set_env_line(lines, 'OPENOBSERVE_BASIC_AUTH', expected_basic)
    cur['OPENOBSERVE_BASIC_AUTH'] = expected_basic
    changed = True

  if changed or not env_path.exists():
    env_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f'.{env_path.name}.', dir=str(env_path.parent))
    tmp_path = Path(tmp_name)
    try:
      os.fchmod(fd, 0o600)
      with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines).rstrip() + '\n')
      os.replace(tmp_path, env_path)
    except Exception:
      tmp_path.unlink(missing_ok=True)
      raise
    print(f'OK: provisioned missing secrets in {env_path}')
  else:
    os.chmod(env_path, 0o600)
    print(f'OK: secrets already present in {env_path}')

  return cur


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--env-file', type=Path, default=Path('.env'))
  args = parser.parse_args()
  ensure_secrets(args.env_file.resolve())
  return 0


if __name__ == '__main__':
  sys.exit(main())
