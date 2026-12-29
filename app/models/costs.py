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
app/models/costs.py

SQLAlchemy DB models for bills from energy providers
"""

from sqlalchemy import func

from app.models import DB
from app.models.tenant import ProfileModel


class __CostsModel:
    __table_args__ = {"schema": 'costs'}


class EnergaBillsModel(__CostsModel, DB.Model):
    __tablename__ = 'energa_bills'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True, autoincrement=True)
    zone = DB.Column(DB.String(5), server_default='L') # DEFAULT 'L'::character varying, -- Strefa
    period_start = DB.Column(DB.TIMESTAMP, nullable=False) #  NOT NULL, -- Data odczytu - od
    period_end = DB.Column(DB.TIMESTAMP, nullable=False) #  NOT NULL, -- Data odczytu - do
    periods_count = DB.Column(DB.Integer, server_default='1') #  DEFAULT 1, -- Liczba "miesięcznych" cykli
    positive_balance_sum = DB.Column(DB.Float)
    consumed_from_vstorage = DB.Column(DB.Float, server_default='0') #  DEFAULT 0, -- Pobranie z magazynu
    negative_balance_sum = DB.Column(DB.Float)
    sent_to_vstorage = DB.Column(DB.Float, server_default='0') #  DEFAULT 0, -- Skorygowane wprowadzenie do sieci
    consumed_in_total = DB.Column(DB.Float, nullable=False) #  NOT NULL, -- Pobór z sieci
    consumed_from_energa = DB.Column(DB.Float, nullable=False) #  NOT NULL, -- Saldo bieżące energii
    stored_in_vstorage = DB.Column(DB.Float, server_default='0') #  DEFAULT 0, -- Razem w magazynie
    # costs for sent_to_vstorage (in MWh)
    active_energy_excise = DB.Column(DB.Float, nullable=False) #  NOT NULL,
    # actual invoiced monetary amounts (exact decimal, nullable for legacy rows)
    amount_paid_net = DB.Column(DB.Numeric(12, 2), nullable=True)
    amount_paid_gross = DB.Column(DB.Numeric(12, 2), nullable=True)
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), nullable=False) #  NOT NULL,
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record

    @classmethod
    def get_new_bill_dates(cls, tenant_id: int) -> tuple[str, str]:
        """Returns Tuple with start and end date for next bill
        """
        from operator import itemgetter

        from app.db import get_query_text

        bind_arguments = {'tenant_id': tenant_id}
        dates_est = DB.session.execute(get_query_text('costs/new_bill_dates'), params=bind_arguments).fetchone()
        DB.session.commit()
        return itemgetter('bill_start', 'bill_end')(dates_est._asdict())

    @classmethod
    def get_bill_estimates(cls, tenant_id: int, period_start: str, period_end: str) -> dict:
        """Returns Dict with all values estimated for given period
        """
        from app.db import get_query_text

        bind_arguments = {
            'tenant_id': tenant_id,
            'period_start': period_start,
            'period_end': period_end,
        }
        bill_est = DB.session.execute(get_query_text('costs/energa_bills_estimate'), params=bind_arguments).fetchone()
        DB.session.commit()
        return bill_est._asdict()


class EnergaTariffModel(__CostsModel, DB.Model):
    __tablename__ = 'energa_tariff'

    id = DB.Column(DB.Integer, DB.Identity(), primary_key=True, autoincrement=True) # NOT NULL DEFAULT nextval('pv.energa_tariff_id_seq'::regclass),
    tenant_id = DB.Column(DB.Integer, DB.ForeignKey(ProfileModel.id), nullable=False, primary_key=True) # NOT NULL,
    # -- costs for consumed_from_energa (in kWh)
    active_energy_price = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Energia czynna (całodobowa)
    variable_network_fee = DB.Column(DB.Float) # , # -- Opłata sieciowa zmienna (całodobowa)
    quality_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata jakościowa
    #-- costs for NVL(positive_balance_sum, consumed_from_energa) (in kWh)
    oze_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata OZE
    cogeneration_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata kogeneracyjna,
    #-- costs based on periods_count
    subcription_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata abodamentowa
    fixed_network_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata sieciowa stała
    transitional_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata przejściowa
    power_fee = DB.Column(DB.Float ,nullable=False) #  NOT NULL, # -- Opłata mocowa
    #--
    vat = DB.Column(DB.Integer, server_default='23') #  DEFAULT 23, # -- VAT
    #--
    valid_from = DB.Column(DB.TIMESTAMP ,nullable=False) #  NOT NULL,
    valid_to = DB.Column(DB.TIMESTAMP) # ,
    #-- settlement regime, freeze limits, and provenance (nullable for legacy rows)
    settlement_regime = DB.Column(DB.String(32), nullable=True)
    feed_in_value = DB.Column(DB.Numeric(10, 4), nullable=True)
    freeze_limit_kwh = DB.Column(DB.Numeric(12, 2), nullable=True)
    over_limit_energy_price = DB.Column(DB.Numeric(10, 4), nullable=True)
    over_limit_distribution_price = DB.Column(DB.Numeric(10, 4), nullable=True)
    source = DB.Column(DB.String(64), nullable=True)
    source_url = DB.Column(DB.String(512), nullable=True)
    confidence = DB.Column(DB.String(16), nullable=True)
    # tracking updates
    create_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we created this record
    update_ts = DB.Column(DB.TIMESTAMP, nullable=False, server_default=func.now(), server_onupdate=func.now()) #  When we update this record
