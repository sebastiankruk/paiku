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
"""Tests for app/config.py single configuration surface and validation."""
from pathlib import Path

import pytest

from app.config import ConfigError, as_bool, as_float, as_int, build

REPO_ROOT = Path(__file__).resolve().parent.parent
PAIKU_TOML = REPO_ROOT / 'paiku.toml'


def _base_env():
  return {
    'PAIKU_SECRET_KEY': 's' * 32,
    'PAIKU_SECURITY_PASSWORD_SALT': 't' * 32,
    'PAIKU_DB_URL': 'postgresql://paiku:pw123@localhost:5432/paiku',
    'PAIKU_POSTGRES_PASSWORD': 'pw123',
  }


def test_build_reads_paiku_toml_and_env_overrides(tmp_path):
  env = _base_env()
  env['PUBLIC_URL'] = 'https://override.example/'
  env['SAVINGS_DEPOSIT_COEF'] = '0.75'
  resolved = build(config_path=PAIKU_TOML, env_path=tmp_path / '.env', environ=env)
  assert resolved['PUBLIC_URL'] == 'https://override.example/'
  assert resolved['SAVINGS_DEPOSIT_COEF'] == 0.75
  assert resolved['SAVINGS_ENABLED'] is True
  assert resolved['SAVINGS_CURRENCY'] == 'PLN'


def test_missing_required_credential_raises(tmp_path):
  env = _base_env()
  del env['PAIKU_SECRET_KEY']
  with pytest.raises(ConfigError, match='PAIKU_SECRET_KEY'):
    build(config_path=PAIKU_TOML, env_path=tmp_path / '.env', environ=env)


def test_mismatched_postgres_password_raises(tmp_path):
  env = _base_env()
  env['PAIKU_POSTGRES_PASSWORD'] = 'wrong'
  with pytest.raises(ConfigError, match='does not match'):
    build(config_path=PAIKU_TOML, env_path=tmp_path / '.env', environ=env)


def test_mail_ssl_and_tls_mutex_raises(tmp_path):
  env = _base_env()
  env['MAIL_USE_SSL'] = 'true'
  env['MAIL_USE_TLS'] = 'true'
  with pytest.raises(ConfigError, match='mutually exclusive'):
    build(config_path=PAIKU_TOML, env_path=tmp_path / '.env', environ=env)


def test_coercers_validate_types():
  assert as_bool('k', 'yes') is True
  assert as_bool('k', '0') is False
  assert as_int('k', '42') == 42
  assert as_float('k', '0.8') == 0.8
  with pytest.raises(ConfigError):
    as_bool('k', 'maybe')
  with pytest.raises(ConfigError):
    as_int('k', True)
  with pytest.raises(ConfigError):
    as_float('k', 'abc')
