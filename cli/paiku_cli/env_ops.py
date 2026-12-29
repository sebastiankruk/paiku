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
"""Environment and secret generation utilities for paiku-cli (stdlib only)."""
from __future__ import annotations

import base64
import importlib.resources
import os
import re
import secrets
import tempfile
from pathlib import Path

REQUIRED_SECRETS = (
  'PAIKU_SECRET_KEY',
  'PAIKU_SECURITY_PASSWORD_SALT',
  'PAIKU_POSTGRES_PASSWORD',
)


def strip_quotes(val: str | None) -> str:
  if not val:
    return ''
  s = val.strip()
  if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
    return s[1:-1]
  return s


def mask_secret(val: str | None) -> str:
  s = strip_quotes(val)
  if not s:
    return '<unset>'
  if len(s) <= 8:
    return '****'
  return f'{s[:4]}...{s[-4:]}'


def parse_env_file(path: Path) -> tuple[list[str], dict[str, str]]:
  if not path.exists():
    return [], {}
  lines = path.read_text(encoding='utf-8').splitlines()
  data: dict[str, str] = {}
  for line in lines:
    stripped = line.strip()
    if not stripped or stripped.startswith('#') or '=' not in stripped:
      continue
    k, v = stripped.split('=', 1)
    data[k.strip()] = strip_quotes(v)
  return lines, data


def set_env_line(lines: list[str], key: str, value: str) -> list[str]:
  pat = re.compile(rf'^\s*(?:export\s+)?{re.escape(key)}\s*=')
  out: list[str] = []
  updated = False
  rendered = f'{key}={value}'
  for existing in lines:
    if pat.match(existing):
      out.append(rendered)
      updated = True
    else:
      out.append(existing)
  if not updated:
    if out and out[-1].strip():
      out.append('')
    out.append(rendered)
  return out


def generate_openobserve_password(length: int = 36) -> str:
  low = 'abcdefghijklmnopqrstuvwxyz'
  up = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  dig = '0123456789'
  spec = '-_@#%+=:,.'
  chars = [secrets.choice(low), secrets.choice(up), secrets.choice(dig), secrets.choice(spec)]
  alphabet = low + up + dig + spec
  chars.extend(secrets.choice(alphabet) for _ in range(max(16, length) - len(chars)))
  secrets.SystemRandom().shuffle(chars)
  return ''.join(chars)


def configure_env(
    env_path: Path,
    public_url: str = 'http://127.0.0.1:8085/',
    web_port: int = 8085,
    postgres_port: int = 5435,
    openobserve_port: int = 5085,
    solaredge_client_id: str = '',
    solaredge_client_secret: str = '',
    rotate_secrets: bool = False,
) -> dict[str, str]:
  """Create or update a Paiku .env file safely with mode 0600."""
  lines, data = parse_env_file(env_path)
  if rotate_secrets or len(data.get('PAIKU_SECRET_KEY', '')) < 32:
    data['PAIKU_SECRET_KEY'] = secrets.token_hex(32)
    lines = set_env_line(lines, 'PAIKU_SECRET_KEY', data['PAIKU_SECRET_KEY'])
  if rotate_secrets or len(data.get('PAIKU_SECURITY_PASSWORD_SALT', '')) < 32:
    data['PAIKU_SECURITY_PASSWORD_SALT'] = secrets.token_hex(32)
    lines = set_env_line(lines, 'PAIKU_SECURITY_PASSWORD_SALT', data['PAIKU_SECURITY_PASSWORD_SALT'])
  if rotate_secrets or len(data.get('PAIKU_POSTGRES_PASSWORD', '')) < 24:
    data['PAIKU_POSTGRES_PASSWORD'] = secrets.token_hex(24)
    lines = set_env_line(lines, 'PAIKU_POSTGRES_PASSWORD', data['PAIKU_POSTGRES_PASSWORD'])

  pg_pw = data['PAIKU_POSTGRES_PASSWORD']
  data['PAIKU_DB_URL'] = f'postgresql://pvuser:{pg_pw}@postgres:5432/pvstats'
  lines = set_env_line(lines, 'PAIKU_DB_URL', data['PAIKU_DB_URL'])

  norm_url = public_url if public_url.endswith('/') else public_url + '/'
  for k, v in (
    ('PUBLIC_URL', norm_url),
    ('WEB_PORT', str(web_port)),
    ('POSTGRES_PORT', str(postgres_port)),
    ('OPENOBSERVE_HOST_PORT', str(openobserve_port)),
  ):
    data[k] = v
    lines = set_env_line(lines, k, v)

  if solaredge_client_id:
    data['PAIKU_SOLAREDGE_CLIENT_ID'] = solaredge_client_id
    lines = set_env_line(lines, 'PAIKU_SOLAREDGE_CLIENT_ID', solaredge_client_id)
  if solaredge_client_secret:
    data['PAIKU_SOLAREDGE_CLIENT_SECRET'] = solaredge_client_secret
    lines = set_env_line(lines, 'PAIKU_SOLAREDGE_CLIENT_SECRET', solaredge_client_secret)

  oo_user = data.get('OPENOBSERVE_ROOT_USER') or 'admin@paiku.local'
  data['OPENOBSERVE_ROOT_USER'] = oo_user
  lines = set_env_line(lines, 'OPENOBSERVE_ROOT_USER', oo_user)
  if rotate_secrets or len(data.get('OPENOBSERVE_ROOT_PASSWORD', '')) < 16:
    data['OPENOBSERVE_ROOT_PASSWORD'] = generate_openobserve_password()
    lines = set_env_line(lines, 'OPENOBSERVE_ROOT_PASSWORD', data['OPENOBSERVE_ROOT_PASSWORD'])
  basic = base64.b64encode(f"{oo_user}:{data['OPENOBSERVE_ROOT_PASSWORD']}".encode()).decode('ascii')
  data['OPENOBSERVE_BASIC_AUTH'] = basic
  lines = set_env_line(lines, 'OPENOBSERVE_BASIC_AUTH', basic)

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
  return data


def _copy_traversable(src_root, dst_root: Path) -> None:
  for entry in src_root.iterdir():
    target = dst_root / entry.name
    if entry.is_dir():
      _copy_traversable(entry, target)
    elif entry.is_file() and not target.exists():
      dst_root.mkdir(parents=True, exist_ok=True)
      target.write_bytes(entry.read_bytes())


def stage_templates(target_dir: Path) -> None:
  """Copy bundled deployment templates into target_dir if absent (works inside .pyz zipapps)."""
  tpl_root = importlib.resources.files('paiku_cli').joinpath('_templates')
  if not tpl_root.is_dir():
    return
  target_dir.mkdir(parents=True, exist_ok=True)
  _copy_traversable(tpl_root, target_dir)
