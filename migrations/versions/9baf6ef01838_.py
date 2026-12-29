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

Revision ID: 9baf6ef01838
Revises: b839739a360a
Create Date: 2022-10-23 22:17:30.175138

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9baf6ef01838'
down_revision = 'b839739a360a'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(table_name='energa', 
                    column_name='password_enc', 
                    new_column_name='password', 
                    type_=sa.String(length=256),
                    schema='service')
    op.alter_column(table_name='solaredge', 
                    column_name='api_key', 
                    type_=sa.String(length=256),
                    schema='service')

def downgrade():
    op.alter_column(table_name='energa', 
                    column_name='password', 
                    new_column_name='password_enc', 
                    type_=sa.String(length=100),
                    schema='service')
    op.alter_column(table_name='solaredge', 
                    column_name='api_key', 
                    type_=sa.String(length=100),
                    schema='service')
