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
costs.py

Costs, bills, and tariffs
"""
from datetime import date, datetime

from flask import Blueprint, jsonify, make_response, redirect, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.wrappers import Response

from app.fn import render
from app.models import DB
from app.models.costs import EnergaBillsModel, EnergaTariffModel
from app.models.tenant import ProfileModel

BP = Blueprint('costs', __name__, url_prefix='/costs')

# =================== bills =====================

@BP.route('bills', methods=['GET'])
@login_required
def bills() -> str:
    from app.db import check_sync_status

    _bills = EnergaBillsModel.query\
                             .filter_by(tenant_id = current_user.tenant_id)\
                             .order_by(EnergaBillsModel.period_start.desc())\
                             .all()
    sync_status: tuple = check_sync_status(tenant_id=current_user.tenant_id)

    return render('costs/bills.html',
                  bills=_bills,
                  needs_bills=sync_status[1],
                  bills_incorrect=sync_status[2])

@BP.route('bill/<int:bill_id>/delete', methods=['POST'])
@login_required
def delete_bill(bill_id) -> Response:

    if not ProfileModel.is_demo_tenant(current_user.tenant_id):
        bill_obj = EnergaBillsModel.query.filter_by(id=bill_id, tenant_id=current_user.tenant_id).first_or_404()
        DB.session.delete(bill_obj)
        DB.session.commit()

    return redirect(url_for('costs.bills'))

@BP.route('bill', methods=['POST'])
@BP.route('bill/<int:bill_id>', methods=['POST'])
@login_required
def update_bill(bill_id=None) -> Response:

    if ProfileModel.is_demo_tenant(current_user.tenant_id):
        return redirect(url_for('costs.bill'))

    if bill_id is None:
        _bill = EnergaBillsModel(tenant_id=current_user.tenant_id)
    else:
        _bill = EnergaBillsModel.query.filter_by(id=bill_id, tenant_id=current_user.tenant_id).first_or_404()

    bill_period_start: str = request.form.get('bill_period_start')
    bill_period_end: str = request.form.get('bill_period_end')

    if bill_period_start is None or bill_period_end is None:
        from flask import abort
        abort(400)

    if 'update-bill-estimates' in request.form:
        return redirect(url_for('costs.bill', bill_id=bill_id, period_start=bill_period_start, period_end=bill_period_end))

    _bill.period_start = datetime.strptime(bill_period_start, '%Y-%m-%d') if bill_period_start else date.today()
    _bill.period_end = datetime.strptime(bill_period_end, '%Y-%m-%d') if bill_period_end else None

    _bill.periods_count = int(request.form.get('bill_periods_count') or 1)
    _bill.positive_balance_sum = float(request.form.get('bill_positive_balance_sum') or 0.0)
    _bill.consumed_in_total = float(request.form.get('bill_consumed_in_total') or 0.0)
    _bill.consumed_from_energa = float(request.form.get('bill_consumed_from_energa') or 0.0)
    _bill.consumed_from_vstorage = float(request.form.get('bill_consumed_from_vstorage') or 0.0)
    _bill.negative_balance_sum = float(request.form.get('bill_negative_balance_sum') or 0.0)
    _bill.sent_to_vstorage = float(request.form.get('bill_sent_to_vstorage') or 0.0)
    _bill.stored_in_vstorage = float(request.form.get('bill_stored_in_vstorage') or 0.0)
    _bill.active_energy_excise = float(request.form.get('bill_active_energy_excise') or 0.0)
    _bill.zone = request.form.get('bill_zone') or 'L'
    paid_net_raw = (request.form.get('bill_amount_paid_net') or '').strip()
    paid_gross_raw = (request.form.get('bill_amount_paid_gross') or '').strip()
    from decimal import Decimal
    _bill.amount_paid_net = Decimal(paid_net_raw) if paid_net_raw else None
    _bill.amount_paid_gross = Decimal(paid_gross_raw) if paid_gross_raw else None
    _bill.update_ts = func.now()

    DB.session.add(_bill)
    DB.session.commit()

    return redirect(url_for('costs.bill', bill_id=_bill.id))

@BP.route('bill', methods=['GET'])
@BP.route('bill/<int:bill_id>', methods=['GET'])
@login_required
def bill(bill_id=None, period_start=None, period_end=None) -> str:
    from app.db import check_sync_status

    period_start: str = request.args.get('period_start', None)
    period_end: str = request.args.get('period_end', None)

    is_updated_period: bool = period_start is not None and period_end is not None

    sync_status: tuple = check_sync_status(tenant_id=current_user.tenant_id)

    if is_updated_period or bill_id is None:
        if not is_updated_period:
            period_start, period_end = EnergaBillsModel.get_new_bill_dates(current_user.tenant_id)
        _bill = EnergaBillsModel.get_bill_estimates(current_user.tenant_id, period_start, period_end)
        if is_updated_period:
            _bill['id'] = bill_id
    else:
        _bill = EnergaBillsModel.query.filter_by(id=bill_id, tenant_id=current_user.tenant_id).first_or_404()

    _bills = EnergaBillsModel.query\
                             .filter_by(tenant_id = current_user.tenant_id)\
                             .order_by(EnergaBillsModel.period_start.desc())\
                             .all()

    return render('costs/bills.html',
                  bill=_bill,
                  bills=_bills,
                  needs_bills=sync_status[1],
                  bills_incorrect=sync_status[2]
                  )

@BP.route('bill/estimates/<period_start>/<period_end>', methods=['GET'])
@login_required
def bill_estimates(period_start: str, period_end: str) -> Response:
    return make_response(jsonify(EnergaBillsModel.get_bill_estimates(current_user.tenant_id, period_start, period_end)), 200)

@BP.route('bill/next/dates', methods=['GET'])
@login_required
def bill_next_dates():
    return make_response(jsonify(EnergaBillsModel.get_new_bill_dates(current_user.tenant_id)), 200)


# =================== TARIFFS =====================

@BP.route('tariffs', methods=['GET'])
@login_required
def tariffs():
    _tariffs = EnergaTariffModel.query\
                                .filter_by(tenant_id = current_user.tenant_id)\
                                .order_by(EnergaTariffModel.valid_from.desc())\
                                .all()

    return render('costs/tariffs.html',
                            tariffs=_tariffs)

@BP.route('tariff/<int:tariff_id>/delete', methods=['POST'])
@login_required
def delete_tariff(tariff_id) -> Response:
    if not ProfileModel.is_demo_tenant(current_user.tenant_id):
        tariff_obj = EnergaTariffModel.query.filter_by(id=tariff_id, tenant_id=current_user.tenant_id).first_or_404()
        DB.session.delete(tariff_obj)
        DB.session.commit()

    return redirect(url_for('costs.tariffs'))

@BP.route('tariff', methods=['POST'])
@BP.route('tariff/<int:tariff_id>', methods=['POST'])
@login_required
def update_tariff(tariff_id=None) -> Response:

    if ProfileModel.is_demo_tenant(current_user.tenant_id):
        return redirect(url_for('costs.tariff'))

    if tariff_id is None:
        _tariff = EnergaTariffModel(tenant_id=current_user.tenant_id)
    else:
        _tariff = EnergaTariffModel.query.filter_by(id=tariff_id, tenant_id=current_user.tenant_id).first_or_404()

    tariff_valid_from = request.form.get('tariff_valid_from')
    tariff_valid_to = request.form.get('tariff_valid_to')

    _tariff.valid_from = datetime.strptime(tariff_valid_from, '%Y-%m-%d') if tariff_valid_from else date.today()
    _tariff.valid_to = datetime.strptime(tariff_valid_to, '%Y-%m-%d') if tariff_valid_to else None

    _tariff.active_energy_price = float(request.form.get('tariff_active_energy_price') or 0.0)
    _tariff.variable_network_fee = float(request.form.get('tariff_variable_network_fee') or 0.0)
    _tariff.quality_fee = float(request.form.get('tariff_quality_fee') or 0.0)
    _tariff.oze_fee = float(request.form.get('tariff_oze_fee') or 0.0)
    _tariff.cogeneration_fee = float(request.form.get('tariff_cogeneration_fee') or 0.0)
    _tariff.subcription_fee = float(request.form.get('tariff_subcription_fee') or 0.0)
    _tariff.fixed_network_fee = float(request.form.get('tariff_fixed_network_fee') or 0.0)
    _tariff.transitional_fee = float(request.form.get('tariff_transitional_fee') or 0.0)
    _tariff.power_fee = float(request.form.get('tariff_power_fee') or 0.0)
    _tariff.vat = int(float(request.form.get('tariff_vat') or 23))
    from decimal import Decimal
    _tariff.settlement_regime = (request.form.get('tariff_settlement_regime') or 'net-metering').strip()
    feed_in_raw = (request.form.get('tariff_feed_in_value') or '').strip()
    freeze_raw = (request.form.get('tariff_freeze_limit_kwh') or '').strip()
    over_e_raw = (request.form.get('tariff_over_limit_energy_price') or '').strip()
    over_d_raw = (request.form.get('tariff_over_limit_distribution_price') or '').strip()
    _tariff.feed_in_value = Decimal(feed_in_raw) if feed_in_raw else None
    _tariff.freeze_limit_kwh = Decimal(freeze_raw) if freeze_raw else None
    _tariff.over_limit_energy_price = Decimal(over_e_raw) if over_e_raw else None
    _tariff.over_limit_distribution_price = Decimal(over_d_raw) if over_d_raw else None
    _tariff.source = 'user'
    _tariff.source_url = (request.form.get('tariff_source_url') or '').strip() or None
    confidence = (request.form.get('tariff_confidence') or 'confirmed').strip()
    _tariff.confidence = confidence if confidence in ('assumed', 'confirmed') else 'confirmed'
    _tariff.update_ts = func.now()

    DB.session.add(_tariff)
    DB.session.commit()

    if tariff_id is None:
        # we need to close other tariffs
        EnergaTariffModel.query\
                         .filter_by(tenant_id = current_user.tenant_id)\
                         .filter_by(valid_to = None)\
                         .filter(EnergaTariffModel.id != _tariff.id)\
                         .update({
                             'valid_to': date.today(),
                             'update_ts': func.now()
                          })
        DB.session.commit()


    return redirect(url_for('costs.tariff', tariff_id=_tariff.id))

@BP.route('tariff', methods=['GET'])
@BP.route('tariff/<int:tariff_id>', methods=['GET'])
@login_required
def tariff(tariff_id=None):
    _tariff = {
                'valid_from': date.today(),
                'valid_to': None,
                'active_energy_price': '',
                'variable_network_fee': '',
                'quality_fee': '',
                'oze_fee': '',
                'cogeneration_fee': '',
                'subcription_fee': '',
                'fixed_network_fee': '',
                'transitional_fee': '',
                'power_fee': '',
                'vat': 23,
                'settlement_regime': 'net-metering',
                'feed_in_value': '',
                'freeze_limit_kwh': '',
                'over_limit_energy_price': '',
                'over_limit_distribution_price': '',
                'source': 'user',
                'source_url': '',
                'confidence': 'confirmed',
            } if tariff_id is None else \
            EnergaTariffModel.query.filter_by(id=tariff_id, tenant_id=current_user.tenant_id).first_or_404()

    _tariffs = EnergaTariffModel.query\
                                .filter_by(tenant_id = current_user.tenant_id)\
                                .order_by(EnergaTariffModel.valid_from.desc())\
                                .all()

    return render('costs/tariffs.html',
                  tariff=_tariff,
                  tariffs=_tariffs)
