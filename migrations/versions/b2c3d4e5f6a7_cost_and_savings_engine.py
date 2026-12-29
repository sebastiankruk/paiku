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
"""Extend costs.energa_tariff and costs.energa_bills for savings engine.

Revision ID: b2c3d4e5f6a7
Revises: f1c2e3d4a5b6
Create Date: 2026-12-28 22:10:00.000000
"""
from alembic import op

revision = 'b2c3d4e5f6a7'
down_revision = 'f1c2e3d4a5b6'
branch_labels = None
depends_on = None

UPGRADE_STMTS = (
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS settlement_regime VARCHAR(32)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS feed_in_value NUMERIC(10, 4)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS freeze_limit_kwh NUMERIC(12, 2)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS over_limit_energy_price NUMERIC(10, 4)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS over_limit_distribution_price NUMERIC(10, 4)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS source VARCHAR(64)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS source_url VARCHAR(512)',
  'ALTER TABLE costs.energa_tariff ADD COLUMN IF NOT EXISTS confidence VARCHAR(16)',
  'ALTER TABLE costs.energa_bills ADD COLUMN IF NOT EXISTS amount_paid_net NUMERIC(12, 2)',
  'ALTER TABLE costs.energa_bills ADD COLUMN IF NOT EXISTS amount_paid_gross NUMERIC(12, 2)',
)

DOWNGRADE_STMTS = (
  'ALTER TABLE costs.energa_bills DROP COLUMN IF EXISTS amount_paid_gross',
  'ALTER TABLE costs.energa_bills DROP COLUMN IF EXISTS amount_paid_net',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS confidence',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS source_url',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS source',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS over_limit_distribution_price',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS over_limit_energy_price',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS freeze_limit_kwh',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS feed_in_value',
  'ALTER TABLE costs.energa_tariff DROP COLUMN IF EXISTS settlement_regime',
)


def upgrade():
  for stmt in UPGRADE_STMTS:
    op.execute(stmt)


def downgrade():
  for stmt in DOWNGRADE_STMTS:
    op.execute(stmt)
