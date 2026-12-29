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
app/models/pv.py

SQLAlchemy DB models for timeseries on produced and consumed energey
"""
from sqlalchemy import func

from app.models import DB
from app.models.tenant import ProfileModel


class __PVModel:
    __table_args__ = {"schema": 'pv'}


class SolarEdgeModel(__PVModel, DB.Model):
    __tablename__ = 'solaredge'

    ts = DB.Column(DB.TIMESTAMP, primary_key=True, nullable=False)  # NOT NULL,
    value = DB.Column(DB.Float)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), primary_key=True, nullable=False) #  NOT NULL,
    # tracking updates
    ingest_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now()) #  When we ingested this record


class EnergaModel(__PVModel, DB.Model):
    __tablename__ = 'energa'

    ts = DB.Column(DB.TIMESTAMP, primary_key=True, nullable=False) # NOT NULL,
    zone_1 = DB.Column(DB.Float) #,
    zone_2 = DB.Column(DB.Float) #,
    zone_3 = DB.Column(DB.Float) #,
    tariff_avg = DB.Column(DB.Float) #,
    estimated = DB.Column(DB.Boolean, nullable=False) # NOT NULL,
    producer = DB.Column(DB.Boolean, primary_key=True, nullable=False) # NOT NULL,
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), primary_key=True, nullable=False) #  NOT NULL,
    # tracking updates
    ingest_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now()) #  When we ingested this record


class EnergaStorageModel(__PVModel, DB.Model):
    __tablename__ = 'energa_storage'

    hour = DB.Column(DB.TIMESTAMP, primary_key=True, nullable=False) #  NOT NULL,
    produced = DB.Column(DB.Float) # ,
    consumed = DB.Column(DB.Float) # ,
    period_produced = DB.Column(DB.Float) # ,
    period_consumed = DB.Column(DB.Float) # ,
    acc_produced = DB.Column(DB.Float) # ,
    acc_consumed = DB.Column(DB.Float) # ,
    in_storage = DB.Column(DB.Float) # ,
    consumed_from_storage = DB.Column(DB.Float) # ,
    consumed_from_energa = DB.Column(DB.Float) # ,
    rn = DB.Column(DB.Integer, nullable=False) #  NOT NULL,
    tenant_id = DB.Column(DB.Integer,
                          DB.ForeignKey(ProfileModel.id),
                          primary_key=True,
                          nullable=False) #  NOT NULL,
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP,
                          nullable=False,
                          server_default=func.now()) #  When we created this record

    @classmethod
    def get_data(cls, tenant_id: int, period_start: str, period_end: str) -> list:
        """Returns Dict with all values estimated for given period
        """
        from app.db import read_data
        return read_data('pv/in_storage', tenant_id, period_start, period_end)

class EnergyModel(__PVModel, DB.Model):
    __tablename__ = 'energy'

    hour = DB.Column(DB.TIMESTAMP, primary_key=True, nullable=False) #  NOT NULL,
    pv_produced = DB.Column(DB.Float) # ,
    en_sent = DB.Column(DB.Float) # ,
    en_received = DB.Column(DB.Float) # ,
    self_consumed = DB.Column(DB.Float) # ,
    consumed = DB.Column(DB.Float) # ,
    en_stored = DB.Column(DB.REAL) # ,
    in_storage = DB.Column(DB.Float) # ,
    consumed_from_storage = DB.Column(DB.Float) # ,
    consumed_from_energa = DB.Column(DB.Float) # ,
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), primary_key=True, nullable=False) #  NOT NULL,
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now()) #  When we created this record

    @classmethod
    def get_data(cls, tenant_id: int, period_start: str, period_end: str) -> list:
        """Returns Dict with all values estimated for given period
        """
        from app.db import read_data
        return read_data('pv/produced_consumed', tenant_id, period_start, period_end)

class EnergyStorageDailyModel(__PVModel, DB.Model):
    __tablename__ = 'energy_storage_daily'

    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), primary_key=True, nullable=False)
    day = DB.Column(DB.DATE, primary_key=True, nullable=False)
    energy_stored = DB.Column(DB.Float, nullable=False, server_default='0')  # Energy added to storage this day
    energy_consumed = DB.Column(DB.Float, nullable=False, server_default='0')  # Energy consumed from storage this day
    storage_end_of_day = DB.Column(DB.Float, nullable=False, server_default='0')  # Total in storage at end of day


class EnergyAge(__PVModel, DB.Model):
    __tablename__ = 'energy_age'

    selected_date = DB.Column(DB.DATE, primary_key=True, nullable=False)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), primary_key=True, nullable=False) #  NOT NULL,
    in_storage = DB.Column(DB.Float)
    ts_first_wh = DB.Column(DB.TIMESTAMP, nullable=False) #  NOT NULL,
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now()) #  When we created this record
