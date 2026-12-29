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

"""Add energy_storage_daily table and update energy age calculation functions

Revision ID: e3a57ca217d0
Revises: b10a0072e0d5
Create Date: 2026-02-08 00:49:49.946461

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e3a57ca217d0'
down_revision = 'b10a0072e0d5'
branch_labels = None
depends_on = None


def upgrade():
    # Ensure pv.energy_storage_daily exists on fresh installs (already created manually in prod).
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS pv.energy_storage_daily (
            tenant_id INTEGER NOT NULL REFERENCES tenant.profile(id),
            day DATE NOT NULL,
            energy_stored DOUBLE PRECISION NOT NULL DEFAULT 0,
            energy_consumed DOUBLE PRECISION NOT NULL DEFAULT 0,
            storage_end_of_day DOUBLE PRECISION NOT NULL DEFAULT 0,
            PRIMARY KEY (tenant_id, day)
        )
        """
    )


def downgrade():
    # Drop functions
    op.execute("DROP FUNCTION IF EXISTS pv.f_calculate_energy_age_incremental(INTEGER, DATE)")
    op.execute("DROP FUNCTION IF EXISTS pv.f_sync_energy_storage_daily(INTEGER, DATE)")
    
    # Drop table
    op.execute("DROP TABLE IF EXISTS pv.energy_storage_daily")
