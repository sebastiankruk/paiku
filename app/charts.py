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
charts.py

Charts: REST API
"""
from flask import Blueprint, jsonify
from flask_login import current_user, login_required
from werkzeug.wrappers import Response

from app.models.pv import EnergaStorageModel, EnergyModel

BP = Blueprint('charts', __name__, url_prefix='/charts')

def fix_timerange(period_start, period_end) -> tuple[str, str]:
  """Normalize chart timerange query parameters to full-day timestamp bounds."""
  from datetime import datetime, timedelta
  if not period_start or period_start == '-':
    period_start = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S")
  if not period_end or period_end == '-':
    period_end = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  start_day = period_start.strip().split(' ')[0]
  end_day = period_end.strip().split(' ')[0]
  return f"{start_day} 00:00:00", f"{end_day} 23:59:59"


@BP.route('in_storage/<period_start>/<period_end>', methods=['GET'])
@login_required
def in_storage(period_start: str, period_end: str) -> Response:
  """Returns data for charting in-storage

  Args:
      period_start (str): begin of period
      period_end (str): end of period
  """
  period_start, period_end = fix_timerange(period_start, period_end)
  in_storage_data = EnergaStorageModel.get_data(current_user.tenant_id, period_start, period_end)

  return jsonify(in_storage_data)

@BP.route('produced_consumed/<period_start>/<period_end>', methods=['GET'])
@login_required
def produced_consumed(period_start: str, period_end: str) -> Response:
  """Returns data for charting in-storage

  Args:
      period_start (str): begin of period
      period_end (str): end of period
  """
  period_start, period_end = fix_timerange(period_start, period_end)
  produced_consumed_data = EnergyModel.get_data(current_user.tenant_id, period_start, period_end)

  return jsonify(produced_consumed_data)


@BP.route('cumulative_savings/<period_start>/<period_end>', methods=['GET'])
@login_required
def cumulative_savings(period_start: str, period_end: str) -> Response:
  """Return cumulative savings chart series matching /dashboard/gain headline."""
  from flask import abort, current_app
  if not current_app.config.get('SAVINGS_ENABLED', True):
    abort(404)

  from app.costs_engine import compute_cumulative_series, compute_savings_report

  start_norm, end_norm = fix_timerange(period_start, period_end)
  report = compute_savings_report(
    tenant_id=current_user.tenant_id,
    period_start=start_norm[:10],
    period_end=end_norm[:10],
  )
  return jsonify(compute_cumulative_series(report))

