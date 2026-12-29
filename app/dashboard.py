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
tenant.py

Dashboard service for a selected tenant
"""

from flask import Blueprint, request, session
from flask_login import current_user, login_required

from app.fn import render, timestamp_template

BP = Blueprint('dashboard', __name__, url_prefix='/dashboard')

@BP.route('', methods=['GET'])
@login_required
def index():

  if current_user.is_authenticated:
    from app.db import check_sync_status, get_query_text
    from app.fn import print_kWh
    from app.models import DB

    range_begin = request.args.get('dp-start', session.get('dp-start', ''))
    range_end = request.args.get('dp-end', session.get('dp-end', ''))
    range_label = request.args.get('dp-label', session.get('dp-label', ''))

    bind_arguments = {
      'tenant_id': current_user.tenant_id,
      'range_begin': range_begin,
      'range_end': range_end
    }
    tenant_stats = DB.session.execute(get_query_text('select_tenant_stats'), params=bind_arguments).fetchone()
    data_updates = DB.session.execute(get_query_text('check_update_dates'), params=bind_arguments).fetchone()
    DB.session.commit()

    sync_status: tuple = check_sync_status(tenant_id=current_user.tenant_id)

    session['dp-start'] = range_begin
    session['dp-end'] = range_end
    session['dp-label'] = range_label

    # Adjust data safely when a fresh tenant has no readings yet
    if tenant_stats is not None:
      pv_produced_total = float(tenant_stats.pv_produced or 0.0)
      self_consumed_val = float(tenant_stats.self_consumed or 0.0)
      en_sent_total = float(tenant_stats.en_sent or 0.0)
      en_stored_val = float(tenant_stats.en_stored or 0.0)
      en_received_val = float(tenant_stats.en_received or 0.0)
      virt_storage_val = float(tenant_stats.virt_storage or 0.0)
      consumed_val = float(tenant_stats.consumed or 0.0)
      consumed_from_energa_val = float(tenant_stats.consumed_from_energa or 0.0)
      last_full_day = tenant_stats.day
    else:
      pv_produced_total = self_consumed_val = en_sent_total = en_stored_val = 0.0
      en_received_val = virt_storage_val = consumed_val = consumed_from_energa_val = 0.0
      last_full_day = None

    produced = pv_produced_total - self_consumed_val
    sent = en_sent_total - en_stored_val

    chart_options = {
      "chart": {
        "type": 'bar',
        "stacked": True,
      },
      "colors": ['#c0dfb5', '#526ec1', '#f8c858', '#eb6566'],
      "yaxis": {
        "show": True,
        "showAlways": True,
        "showForNullSeries": True,
        "opposite": False,
        "reversed": False,
        "logarithmic": False,
        "logBase": 10,
        "tickAmount": 6,
        "forceNiceScale": False,
        "floating": False,
        "labels": {
            "show": True,
            "align": 'right',
            "minWidth": 0,
            "maxWidth": 160,
            "style": {
                "colors": [],
                "fontSize": '12px',
                "fontFamily": 'Helvetica, Arial, sans-serif',
                "fontWeight": 400,
                "cssClass": 'apexcharts-yaxis-label',
            },
            "offsetX": 0,
            "offsetY": 0,
            "rotate": 0,
        },
        "axisBorder": {
            "show": True,
            "color": '#78909C',
            "offsetX": 0,
            "offsetY": 0
        },
        "axisTicks": {
            "show": True,
            "borderType": 'solid',
            "color": '#78909C',
            "width": 6,
            "offsetX": 0,
            "offsetY": 0
        },
        "title": {
            "rotate": -90,
            "offsetX": 0,
            "offsetY": 0,
            "style": {
                "fontSize": '12px',
                "fontFamily": 'Helvetica, Arial, sans-serif',
                "fontWeight": 600,
                "cssClass": 'apexcharts-yaxis-title',
            },
        },
        "crosshairs": {
            "show": True,
            "position": 'back',
            "stroke": {
                "color": '#b6b6b6',
                "width": 1,
                "dashArray": 0,
            },
        },
        "tooltip": {
            "enabled": True,
            "offsetX": 0,
        },
      },
      "title": {
          "text": None,
      },
      "tooltip": {
          "x": {
              "format": timestamp_template(range_begin, range_end)
          }
      },
    }

    return render('dashboard/index.html',
                body_id='dashboard-top',
                energy_pv_produced=print_kWh(produced),
                energy_self_consumed=print_kWh(self_consumed_val),
                energy_en_sent=print_kWh(sent),
                energy_en_stored=print_kWh(en_stored_val),
                energy_en_received=print_kWh(en_received_val),
                energy_virt_storage=print_kWh(virt_storage_val),
                energy_consumed=print_kWh(consumed_val),
                energy_consumed_from_energa=print_kWh(consumed_from_energa_val),
                last_full_day=last_full_day,
                data_updates=data_updates,
                needs_bills=sync_status[1],
                bills_incorrect=sync_status[2],
                chart_options=chart_options,
                chart_series_names=["Wyprodukowano (kWh)", "Oddano (kWh)", "Autokonsumpcja (kWh)", "Skonsumowano (kWh)"],
                range_begin=range_begin,
                range_end=range_end,
                range_label=range_label
              )
  else:
    from flask import abort
    abort(401)

@BP.route('/storage')
@login_required
def storage():

  if current_user.is_authenticated:
    import logging

    from app.db import check_sync_status, get_last_full_day, get_query_text
    from app.fn import print_kWh
    from app.models import DB

    range_begin = request.args.get('dp-start', session.get('dp-start', ''))
    range_end = request.args.get('dp-end', session.get('dp-end', ''))
    range_label = request.args.get('dp-label', session.get('dp-label', ''))

    bind_arguments = {
      'tenant_id': current_user.tenant_id,
      'range_begin': range_begin,
      'range_end': range_end
    }

    logging.debug("Starting storage for tenant %s", current_user.tenant_id)
    data_updates = DB.session.execute(get_query_text('check_update_dates'), params=bind_arguments).fetchone()
    logging.debug("data_updates: %s", data_updates)

    # Check if energy age is already cached - don't calculate if missing
    from datetime import datetime
    if range_end and range_end.strip():
      try:
        target_date = datetime.strptime(range_end, '%Y-%m-%d').date()
      except (ValueError, TypeError):
        target_date = datetime.now().date()
    else:
      target_date = datetime.now().date()

    logging.debug("Looking for cached energy age for date: %s", target_date)

    from sqlalchemy import text
    cached_result = DB.session.execute(
      text("SELECT ts_first_wh, in_storage FROM pv.energy_age WHERE tenant_id = :tenant_id AND selected_date = :target_date"),
      params={'tenant_id': current_user.tenant_id, 'target_date': target_date}
    ).fetchone()

    if cached_result:
      energy_age, in_storage = cached_result
      logging.debug("Using cached energy_age: %s, in_storage: %s", energy_age, in_storage)
    else:
      # Not cached - use yesterday's value or zero
      logging.warning("Energy age not cached for tenant %s on %s", current_user.tenant_id, target_date)
      yesterday_result = DB.session.execute(
        text("SELECT ts_first_wh, in_storage FROM pv.energy_age WHERE tenant_id = :tenant_id AND selected_date < :target_date ORDER BY selected_date DESC LIMIT 1"),
        params={'tenant_id': current_user.tenant_id, 'target_date': target_date}
      ).fetchone()

      if yesterday_result:
        energy_age, in_storage = yesterday_result
        logging.info("Using yesterday's values as fallback")
      else:
        energy_age = None
        in_storage = 0
        logging.warning("No cached data available at all")

    DB.session.commit()

    sync_status: tuple = check_sync_status(tenant_id=current_user.tenant_id)

    session['dp-start'] = range_begin
    session['dp-end'] = range_end
    session['dp-label'] = range_label

    chart_options = {
      "chart": {
        "type": 'area',
      },
      "colors": ['#c0dfb5', '#526ec1', '#f8c858', '#eb6566'],
      "title": {
          "text": 'Wirtualny Magazyn Energii (kWh)',
      },
      "tooltip": {
          "x": {
              "format": timestamp_template(range_begin, range_end)
          }
      },
    }

    return render('dashboard/storage.html',
              body_id='dashboard-top',
              last_full_day=get_last_full_day(current_user.tenant_id),
              data_updates=data_updates,
              energy_age=energy_age,
              needs_bills=sync_status[1],
              bills_incorrect=sync_status[2],
              chart_options=chart_options,
              chart_series_names=["W magazynie (kWh)"],
              range_begin=range_begin,
              range_end=range_end,
              range_label=range_label,
              in_storage=print_kWh(in_storage)
              )
  else:
    from flask import abort
    abort(401)

@BP.route('/usage', methods=['GET'])
@login_required
def usage():

  if current_user.is_authenticated:
    import numbers

    from app import abs_sign
    from app.db import get_query_text
    from app.models import DB

    range_begin = request.args.get('dp-start', session.get('dp-start', ''))
    range_end = request.args.get('dp-end', session.get('dp-end', ''))
    range_label = request.args.get('dp-label', session.get('dp-label', ''))

    bind_arguments = {
      'tenant_id': current_user.tenant_id,
      'range_begin': range_begin,
      'range_end': range_end
    }
    tenant_stats_comparison = DB.session.execute(
      get_query_text('tenant_stats_comparison'), params=bind_arguments
    ).fetchall()
    current_stats_diff = []
    last_full_day = None
    if tenant_stats_comparison:
      baseline = tenant_stats_comparison[0]._mapping
      last_full_day = baseline.get('day')
      current_stats_diff = [
        {
          key: abs_sign(float(baseline[key] or 0) - float(value or 0))
          for (key, value) in stats._mapping.items()
          if isinstance(value, numbers.Number) and isinstance(baseline.get(key), numbers.Number)
        }
        for stats in tenant_stats_comparison[1:]
      ]
    DB.session.commit()

    session['dp-start'] = range_begin
    session['dp-end'] = range_end
    session['dp-label'] = range_label

    return render('dashboard/usage.html',
              body_id='dashboard-top',
              tenant_stats_comparison=tenant_stats_comparison,
              current_stats_diff=current_stats_diff,
              range_begin=range_begin,
              range_end=range_end,
              range_label=range_label,
              last_full_day=last_full_day
              )
  else:
    from flask import abort
    abort(401)

@BP.route('/gain', methods=['GET'])
@login_required
def gain():
  from flask import abort, current_app
  if not current_app.config.get('SAVINGS_ENABLED', True):
    abort(404)

  from app.costs_engine import compute_savings_report
  from app.db import check_sync_status

  range_begin = request.args.get('dp-start', session.get('dp-start', ''))
  range_end = request.args.get('dp-end', session.get('dp-end', ''))
  range_label = request.args.get('dp-label', session.get('dp-label', ''))

  report = compute_savings_report(
    tenant_id=current_user.tenant_id,
    period_start=range_begin or None,
    period_end=range_end or None,
  )
  sync_status: tuple = check_sync_status(tenant_id=current_user.tenant_id)

  session['dp-start'] = range_begin or report['range_begin']
  session['dp-end'] = range_end or report['range_end']
  session['dp-label'] = range_label

  chart_options = {
    "chart": {
      "type": 'area',
    },
    "colors": ['#2e7d32'],
    "title": {
      "text": f"Skumulowane oszczędności ({report['currency']})",
    },
    "tooltip": {
      "x": {
        "format": 'yyyy-MM-dd'
      }
    },
  }

  return render(
    'dashboard/gain.html',
    body_id='dashboard-top',
    report=report,
    needs_bills=sync_status[1],
    bills_incorrect=sync_status[2],
    chart_options=chart_options,
    chart_series_names=[f"Oszczędności narastająco ({report['currency']})"],
    range_begin=report['range_begin'],
    range_end=report['range_end'],
    range_label=range_label,
    last_full_day=report['range_end'],
  )


@BP.route('/gain/export', methods=['GET'])
@login_required
def gain_export():
  from flask import abort, current_app, jsonify
  if not current_app.config.get('SAVINGS_ENABLED', True):
    abort(404)

  from app.costs_engine import compute_savings_report, export_savings_payload

  range_begin = request.args.get('dp-start', session.get('dp-start', ''))
  range_end = request.args.get('dp-end', session.get('dp-end', ''))
  report = compute_savings_report(
    tenant_id=current_user.tenant_id,
    period_start=range_begin or None,
    period_end=range_end or None,
  )
  payload = export_savings_payload(report)
  resp = jsonify(payload)
  resp.headers['Content-Disposition'] = (
    f"attachment; filename=\"paiku-savings-{report['range_begin']}-{report['range_end']}.json\""
  )
  return resp


