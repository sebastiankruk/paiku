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
"""Add composite tenant_id-leading indexes for dashboard performance.

Revision ID: f1c2e3d4a5b6
Revises: a5e0b7c2d9f1
Create Date: 2026-12-28 22:00:00.000000
"""
from alembic import op

revision = 'f1c2e3d4a5b6'
down_revision = 'a5e0b7c2d9f1'
branch_labels = None
depends_on = None

INDEX_STMTS = (
  'CREATE INDEX IF NOT EXISTS ix_pv_solaredge_tenant_ts ON pv.solaredge (tenant_id, ts)',
  'CREATE INDEX IF NOT EXISTS ix_pv_energa_tenant_ts_prod ON pv.energa (tenant_id, ts, producer)',
  'CREATE INDEX IF NOT EXISTS ix_pv_energa_storage_tenant_hour ON pv.energa_storage (tenant_id, hour)',
  'CREATE INDEX IF NOT EXISTS ix_pv_energy_tenant_hour ON pv.energy (tenant_id, hour)',
  'CREATE INDEX IF NOT EXISTS ix_pv_energy_age_tenant_date ON pv.energy_age (tenant_id, selected_date)',
  'CREATE INDEX IF NOT EXISTS ix_pv_energy_storage_daily_tenant_day ON pv.energy_storage_daily (tenant_id, day)',
  'CREATE INDEX IF NOT EXISTS ix_costs_bills_tenant_start ON costs.energa_bills (tenant_id, period_start)',
  'CREATE INDEX IF NOT EXISTS ix_costs_tariff_tenant_from ON costs.energa_tariff (tenant_id, valid_from)',
  'CREATE INDEX IF NOT EXISTS ix_task_sync_tenant_create ON task.sync (tenant_id, create_ts)',
)

DROP_STMTS = (
  'DROP INDEX IF EXISTS pv.ix_pv_solaredge_tenant_ts',
  'DROP INDEX IF EXISTS pv.ix_pv_energa_tenant_ts_prod',
  'DROP INDEX IF EXISTS pv.ix_pv_energa_storage_tenant_hour',
  'DROP INDEX IF EXISTS pv.ix_pv_energy_tenant_hour',
  'DROP INDEX IF EXISTS pv.ix_pv_energy_age_tenant_date',
  'DROP INDEX IF EXISTS pv.ix_pv_energy_storage_daily_tenant_day',
  'DROP INDEX IF EXISTS costs.ix_costs_bills_tenant_start',
  'DROP INDEX IF EXISTS costs.ix_costs_tariff_tenant_from',
  'DROP INDEX IF EXISTS task.ix_task_sync_tenant_create',
)


def upgrade():
  for stmt in INDEX_STMTS:
    op.execute(stmt)


def downgrade():
  for stmt in DROP_STMTS:
    op.execute(stmt)
