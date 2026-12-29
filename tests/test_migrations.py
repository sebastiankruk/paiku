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
"""Tests for Alembic DAG health and upgrade/downgrade paths on real PostgreSQL."""
from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from flask_migrate import downgrade, upgrade
from sqlalchemy import text

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_alembic_single_head_and_revision_length():
  cfg = AlembicConfig()
  cfg.set_main_option('script_location', str(REPO_ROOT / 'migrations'))
  script = ScriptDirectory.from_config(cfg)
  heads = script.get_heads()
  assert len(heads) == 1, f'Expected single Alembic head, got {heads}'
  for rev in script.walk_revisions():
    assert len(rev.revision) <= 32, f'Revision ID too long: {rev.revision}'


def test_new_migrations_downgrade_and_reupgrade(flask_app):
  """Downgrade b2c3d4e5f6a7 and f1c2e3d4a5b6 back to a5e0b7c2d9f1, then upgrade back to head."""
  from app.models import DB

  migrations_dir = str(REPO_ROOT / 'migrations')
  with flask_app.app_context():
    try:
      downgrade(directory=migrations_dir, revision='a5e0b7c2d9f1')
      cols = DB.session.execute(
        text(
          "SELECT column_name FROM information_schema.columns "
          "WHERE table_schema='costs' AND table_name='energa_tariff'"
        )
      ).scalars().all()
      assert 'settlement_regime' not in cols
      assert 'freeze_limit_kwh' not in cols

      upgrade(directory=migrations_dir, revision='head')
      cols_after = DB.session.execute(
        text(
          "SELECT column_name FROM information_schema.columns "
          "WHERE table_schema='costs' AND table_name='energa_tariff'"
        )
      ).scalars().all()
      assert 'settlement_regime' in cols_after
      assert 'freeze_limit_kwh' in cols_after
      assert 'confidence' in cols_after

      idx_count = DB.session.execute(
        text(
          "SELECT COUNT(*) FROM pg_indexes "
          "WHERE indexname IN ('ix_pv_energy_tenant_hour', 'ix_costs_bills_tenant_start', 'ix_costs_tariff_tenant_from')"
        )
      ).scalar()
      assert idx_count == 3
    finally:
      upgrade(directory=migrations_dir, revision='head')
