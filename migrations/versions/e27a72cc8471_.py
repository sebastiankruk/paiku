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

"""empty message

Revision ID: e27a72cc8471
Revises: 706adc2be33c
Create Date: 2022-10-30 00:21:25.962391

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e27a72cc8471'
down_revision = '706adc2be33c'
branch_labels = None
depends_on = None


def upgrade():
    op.create_foreign_key(
        'fk_energa_bills_tenant_id',
        source_schema='bills', source_table='energa_bills',
        referent_schema='tenant', referent_table='profile',
        local_cols=['tenant_id'], remote_cols=['id']
    )


def downgrade():
    op.drop_constraint(
        'fk_energa_bills_tenant_id',
        schema='bills', table_name='energa_bills')
