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

Revision ID: 2adf35b8c961
Revises: 80a708b1030c
Create Date: 2022-09-12 23:07:02.439756

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2adf35b8c961'
down_revision = '80a708b1030c'
branch_labels = None
depends_on = None


def upgrade():
    op.create_foreign_key(
        'fk_user_tenant_id',
        source_schema='tenant', source_table='user',
        referent_schema='tenant', referent_table='profile',
        local_cols=['tenant_id'], remote_cols=['id']
    )
    op.create_foreign_key(
        'fk_fact_power_tenant_id',
        source_schema='tenant', source_table='fact_power',
        referent_schema='tenant', referent_table='profile',
        local_cols=['tenant_id'], remote_cols=['id']
    )
    op.create_foreign_key(
        'fk_energa_tenant_id',
        source_schema='service', source_table='energa',
        referent_schema='tenant', referent_table='profile',
        local_cols=['tenant_id'], remote_cols=['id']
    )
    op.create_foreign_key(
        'fk_solaredge_tenant_id',
        source_schema='service', source_table='solaredge',
        referent_schema='tenant', referent_table='profile',
        local_cols=['tenant_id'], remote_cols=['id']
    )


def downgrade():
    op.drop_constraint(
        'fk_user_tenant_id',
        schema='tenant', table_name='user')
    op.drop_constraint(
        'fk_fact_power_tenant_id',
        schema='tenant', table_name='fact_power')
    op.drop_constraint(
        'fk_energa_tenant_id',
        schema='service', table_name='energa')
    op.drop_constraint(
        'fk_solaredge_tenant_id',
        schema='service', table_name='solaredge')
