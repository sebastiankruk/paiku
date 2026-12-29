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

Revision ID: 2cb495debaec
Revises: 30d429e40da0
Create Date: 2023-05-05 23:07:11.563149

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '2cb495debaec'
down_revision = '30d429e40da0'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(table_name='user', 
                    column_name='email',
                    nullable=False,
                    schema='tenant')


def downgrade():
    op.alter_column(table_name='user', 
                    column_name='email',
                    nullable=True,
                    schema='tenant')
