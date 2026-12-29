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

Revision ID: b839739a360a
Revises: 2adf35b8c961
Create Date: 2022-09-12 23:22:51.295515

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b839739a360a'
down_revision = '2adf35b8c961'
branch_labels = None
depends_on = None


def upgrade():
    op.rename_table(old_table_name='fact_power', new_table_name='power', schema='tenant')

def downgrade():
    op.rename_table(old_table_name='power', new_table_name='fact_power', schema='tenant')
