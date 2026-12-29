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
app/models/task.py

SQLAlchemy DB models for tasks executed by paiku
"""
from sqlalchemy import func

from app.models import DB
from app.models.tenant import ProfileModel


class __TaskModel:
    __table_args__ = {"schema": 'task'}


class SyncModel(__TaskModel, DB.Model):
    __tablename__ = 'sync'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), nullable=False) #  NOT NULL,
    initialize = DB.Column(DB.Boolean, server_default='False', nullable=False)
    start_at = DB.Column(DB.TIMESTAMP, nullable=True)
    finished_at = DB.Column(DB.TIMESTAMP, nullable=True)
    data_from = DB.Column(DB.Date, nullable=True)
    data_to = DB.Column(DB.Date, nullable=True)
    errors = DB.Column(DB.String(256), nullable=True)
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record
