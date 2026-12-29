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

"""SolarEdge API V2 credentials

Revision ID: a5e0b7c2d9f1
Revises: e3a57ca217d0
Create Date: 2026-11-08 00:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a5e0b7c2d9f1'
down_revision = 'e3a57ca217d0'
branch_labels = None
depends_on = None

SCHEMA = 'service'


def upgrade():
    # existing rows hold V1 keys, which SolarEdge retired on 2026-11-03: flag them 'v1_legacy'
    op.add_column('solaredge', sa.Column('auth_mode', sa.String(16), nullable=False, server_default='v1_legacy'), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('client_id', sa.String(256), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('client_secret', sa.String(512), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('refresh_token', sa.String(1024), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('access_token', sa.String(2048), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('token_expires_at', sa.TIMESTAMP(), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('calls_day', sa.Date(), nullable=True), schema=SCHEMA)
    op.add_column('solaredge', sa.Column('calls_today', sa.Integer(), nullable=False, server_default='0'), schema=SCHEMA)
    op.alter_column('solaredge', 'api_key', existing_type=sa.String(256), nullable=True, schema=SCHEMA)


def downgrade():
    # rows without a V1 key cannot satisfy the old NOT NULL constraint
    op.execute(f"DELETE FROM {SCHEMA}.solaredge WHERE api_key IS NULL")
    op.alter_column('solaredge', 'api_key', existing_type=sa.String(256), nullable=False, schema=SCHEMA)
    for col in ('calls_today', 'calls_day', 'token_expires_at', 'access_token', 'refresh_token', 'client_secret', 'client_id', 'auth_mode'):
        op.drop_column('solaredge', col, schema=SCHEMA)
