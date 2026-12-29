#!/usr/bin/env python3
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
# encoding: utf-8
"""
app/models/service.py

SQLAlchemy DB models for exteral service credentials
"""
from sqlalchemy import func

from app.models import DB
from app.models.tenant import ProfileModel


class __ServicesModel:
    __table_args__ = {"schema": 'service'}

class EnergaModel(__ServicesModel, DB.Model):
    __tablename__ = 'energa'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), nullable=False) # tenant.profile.id
    login = DB.Column(DB.String(100), nullable=False)
    _password = DB.Column("password", DB.String(256), nullable=False)
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record

    @property
    def password(self):
        from app.enc import decrypt_secret
        return decrypt_secret(self.tenant_id, self._password)

    @password.setter
    def password(self, new_password):
        from app.enc import encrypt_secret
        self._password = encrypt_secret(self.tenant_id, new_password)


class SolaredgeModel(__ServicesModel, DB.Model):
    __tablename__ = 'solaredge'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), nullable=False) # tenant.profile.id
    site_id = DB.Column(DB.Integer, nullable=True)
    _api_key = DB.Column("api_key", DB.String(256), nullable=True)
    # SolarEdge API V2 credentials: 'v1_legacy' (unusable), 'oauth' or 'api_key'
    auth_mode = DB.Column(DB.String(16), nullable=False, server_default='v1_legacy')
    client_id = DB.Column(DB.String(256), nullable=True)
    _client_secret = DB.Column("client_secret", DB.String(512), nullable=True)
    _refresh_token = DB.Column("refresh_token", DB.String(1024), nullable=True)
    _access_token = DB.Column("access_token", DB.String(2048), nullable=True)
    token_expires_at = DB.Column(DB.TIMESTAMP, nullable=True)
    # API call budget tracking (SolarEdge free tier is credit limited)
    calls_day = DB.Column(DB.Date, nullable=True)
    calls_today = DB.Column(DB.Integer, nullable=False, server_default='0')
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record

    @property
    def api_key(self):
        from app.enc import decrypt_secret
        return decrypt_secret(self.tenant_id, self._api_key) if self._api_key else None

    @api_key.setter
    def api_key(self, api_key):
        from app.enc import encrypt_secret
        self._api_key = encrypt_secret(self.tenant_id, api_key) if api_key else None

    def _get(self, attr):
        from app.enc import decrypt_secret
        v = getattr(self, attr)
        return decrypt_secret(self.tenant_id, v) if v else None

    def _set(self, attr, value):
        from app.enc import encrypt_secret
        setattr(self, attr, encrypt_secret(self.tenant_id, value) if value else None)

    client_secret = property(lambda s: s._get('_client_secret'), lambda s, v: s._set('_client_secret', v))
    refresh_token = property(lambda s: s._get('_refresh_token'), lambda s, v: s._set('_refresh_token', v))
    access_token = property(lambda s: s._get('_access_token'), lambda s, v: s._set('_access_token', v))
