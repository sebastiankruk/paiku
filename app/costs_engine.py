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
"""Cost and savings calculation engine for net-metering installations."""
from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from flask import current_app
from sqlalchemy import text

from app.db import get_query_text
from app.models import DB
from app.models.costs import EnergaBillsModel, EnergaTariffModel
from app.models.tenant import ProfileModel

DEFAULT_SEED_PATH = Path(__file__).resolve().parent.parent / 'costs' / 'tariffs_seed.json'

REQUIRED_TARIFF_FIELDS = (
  'name',
  'valid_from',
  'active_energy_price',
  'variable_network_fee',
  'quality_fee',
  'oze_fee',
  'cogeneration_fee',
  'subcription_fee',
  'fixed_network_fee',
  'transitional_fee',
  'power_fee',
  'vat',
  'source',
  'confidence',
)

VALID_CONFIDENCE = frozenset({'assumed', 'confirmed'})

# Annual capacity-fee (opłata mocowa) monthly bracket delta reference (PLN/month net),
# reported strictly as a separate labelled line and never folded into energy savings.
CAPACITY_BRACKETS_PLN_MONTH: tuple[tuple[Decimal, Decimal], ...] = (
  (Decimal('500'), Decimal('2.66')),
  (Decimal('1200'), Decimal('6.39')),
  (Decimal('2800'), Decimal('10.64')),
  (Decimal('Infinity'), Decimal('14.90')),
)


class TariffSeedError(ValueError):
  """Raised when ``costs/tariffs_seed.json`` contains an invalid entry."""


def _q2(value: Decimal) -> Decimal:
  return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _to_dec(value: Any) -> Decimal | None:
  if value is None:
    return None
  if isinstance(value, Decimal):
    return value
  return Decimal(str(value))


def _parse_iso_date(raw: Any, field: str, entry_name: str) -> date:
  if isinstance(raw, date) and not isinstance(raw, datetime):
    return raw
  if isinstance(raw, datetime):
    return raw.date()
  try:
    return date.fromisoformat(str(raw).strip()[:10])
  except (ValueError, TypeError) as exc:
    raise TariffSeedError(f"Entry '{entry_name}': invalid date for '{field}': {raw!r}") from exc


def validate_seed_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
  """Validate tariff seed entries, raising ``TariffSeedError`` with details on defect."""
  if not isinstance(entries, list) or not entries:
    raise TariffSeedError('Tariff seed must be a non-empty JSON array.')

  validated: list[dict[str, Any]] = []
  for idx, entry in enumerate(entries):
    if not isinstance(entry, dict):
      raise TariffSeedError(f'Entry #{idx}: expected object, got {type(entry).__name__}')
    name = str(entry.get('name') or f'entry#{idx}')

    for field in REQUIRED_TARIFF_FIELDS:
      if field not in entry or entry[field] is None or (isinstance(entry[field], str) and not entry[field].strip()):
        raise TariffSeedError(f"Entry '{name}': missing required field '{field}'")

    if entry['confidence'] not in VALID_CONFIDENCE:
      raise TariffSeedError(
        f"Entry '{name}': invalid confidence '{entry['confidence']}' (expected one of {sorted(VALID_CONFIDENCE)})"
      )

    valid_from = _parse_iso_date(entry['valid_from'], 'valid_from', name)
    valid_to = None
    if entry.get('valid_to') is not None:
      valid_to = _parse_iso_date(entry['valid_to'], 'valid_to', name)
      if valid_to < valid_from:
        raise TariffSeedError(
          f"Entry '{name}': inverted validity window ({valid_from} > {valid_to})"
        )

    freeze_limit = _to_dec(entry.get('freeze_limit_kwh'))
    if freeze_limit is not None:
      if entry.get('over_limit_energy_price') is None:
        raise TariffSeedError(
          f"Entry '{name}': freeze_limit_kwh={freeze_limit} requires over_limit_energy_price"
        )

    validated.append({
      **entry,
      'valid_from_date': valid_from,
      'valid_to_date': valid_to,
      'freeze_limit_dec': freeze_limit,
    })

  return validated


def load_tariffs_seed(
  tenant_id: int | None = None,
  seed_path: Path | str | None = None,
) -> dict[str, Any]:
  """Idempotently load validated tariff seed periods without overwriting user/confirmed rows."""
  path = Path(seed_path) if seed_path else DEFAULT_SEED_PATH
  raw_entries = json.loads(path.read_text(encoding='utf-8'))
  entries = validate_seed_entries(raw_entries)

  if tenant_id is not None:
    tenant_ids = [tenant_id]
  else:
    tenant_ids = [row.id for row in ProfileModel.query.order_by(ProfileModel.id.asc()).all()]

  inserted = 0
  skipped = 0
  reasons: list[str] = []

  for tid in tenant_ids:
    for entry in entries:
      vf_dt = datetime.combine(entry['valid_from_date'], datetime.min.time())
      vt_dt = (
        datetime.combine(entry['valid_to_date'], datetime.min.time())
        if entry['valid_to_date'] is not None
        else None
      )

      existing = (
        EnergaTariffModel.query.filter_by(tenant_id=tid, valid_from=vf_dt).first()
      )
      if existing is not None:
        skipped += 1
        if existing.source == 'user':
          reason = f"tenant={tid} {entry['name']}: skipped (user-edited)"
        elif existing.confidence == 'confirmed':
          reason = f"tenant={tid} {entry['name']}: skipped (confirmed)"
        else:
          reason = f"tenant={tid} {entry['name']}: skipped (already present)"
        reasons.append(reason)
        continue

      tariff = EnergaTariffModel(
        tenant_id=tid,
        valid_from=vf_dt,
        valid_to=vt_dt,
        settlement_regime=entry.get('settlement_regime') or 'net-metering',
        active_energy_price=float(entry['active_energy_price']),
        variable_network_fee=float(entry['variable_network_fee']),
        quality_fee=float(entry['quality_fee']),
        oze_fee=float(entry['oze_fee']),
        cogeneration_fee=float(entry['cogeneration_fee']),
        subcription_fee=float(entry['subcription_fee']),
        fixed_network_fee=float(entry['fixed_network_fee']),
        transitional_fee=float(entry['transitional_fee']),
        power_fee=float(entry['power_fee']),
        vat=int(entry['vat']),
        feed_in_value=_to_dec(entry.get('feed_in_value')),
        freeze_limit_kwh=entry['freeze_limit_dec'],
        over_limit_energy_price=_to_dec(entry.get('over_limit_energy_price')),
        over_limit_distribution_price=_to_dec(entry.get('over_limit_distribution_price')),
        source=str(entry['source']),
        source_url=entry.get('source_url'),
        confidence=str(entry['confidence']),
      )
      DB.session.add(tariff)
      inserted += 1

  DB.session.commit()
  logging.info('Tariff seed load complete: inserted=%d skipped=%d', inserted, skipped)
  return {'inserted': inserted, 'skipped': skipped, 'reasons': reasons}


def _capacity_bracket_fee(annual_kwh: Decimal) -> Decimal:
  for threshold, fee in CAPACITY_BRACKETS_PLN_MONTH:
    if annual_kwh < threshold:
      return fee
  return CAPACITY_BRACKETS_PLN_MONTH[-1][1]


def compute_capacity_bracket_effect(modelled_days: list[dict[str, Any]]) -> Decimal | None:
  """Estimate separate annual capacity-charge (opłata mocowa) bracket delta."""
  by_year: dict[int, list[Decimal]] = {}
  for day_row in modelled_days:
    if not day_row['has_energy']:
      continue
    yr = day_row['day'].year
    bucket = by_year.setdefault(yr, [Decimal('0'), Decimal('0'), Decimal('0')])
    bucket[0] += day_row['kwh_nopv']
    bucket[1] += day_row['kwh_pv']
    bucket[2] += Decimal('1')

  if not by_year:
    return None

  total_delta = Decimal('0')
  for kwh_nopv, kwh_pv, day_count in by_year.values():
    if day_count < Decimal('300'):
      continue
    delta_monthly = _capacity_bracket_fee(kwh_nopv) - _capacity_bracket_fee(kwh_pv)
    total_delta += delta_monthly * Decimal('12')

  return _q2(total_delta) if total_delta != Decimal('0') else Decimal('0.00')


def check_divergence(
  audited_periods: list[dict[str, Any]],
  modelled_days: list[dict[str, Any]],
  tolerance_pct: Decimal = Decimal('5.0'),
  tolerance_abs: Decimal = Decimal('10.0'),
) -> dict[str, Any]:
  """Compare audited bill savings against modelled daily totals for every billed period."""
  divergences: list[dict[str, Any]] = []
  checked = 0

  for bill in audited_periods:
    if bill.get('pv_gain') is None:
      continue
    p_start = bill['period_start'].date() if isinstance(bill['period_start'], datetime) else bill['period_start']
    p_end = bill['period_end'].date() if isinstance(bill['period_end'], datetime) else bill['period_end']
    matching_days = [
      d for d in modelled_days
      if p_start <= d['day'] < p_end and d['saving_gross'] is not None
    ]
    if not matching_days:
      continue
    checked += 1
    modelled_sum = sum((d['saving_gross'] for d in matching_days), Decimal('0'))
    audited_val = Decimal(str(bill['pv_gain']))
    diff = modelled_sum - audited_val
    base = max(abs(audited_val), Decimal('1.00'))
    pct = (abs(diff) / base) * Decimal('100')
    if abs(diff) > tolerance_abs and pct > tolerance_pct:
      divergences.append({
        'bill_id': bill['id'],
        'period_start': p_start.isoformat(),
        'period_end': p_end.isoformat(),
        'audited_gross': _q2(audited_val),
        'modelled_gross': _q2(modelled_sum),
        'diff_gross': _q2(diff),
        'diff_pct': _q2(pct),
      })

  return {
    'checked_periods': checked,
    'within_tolerance': len(divergences) == 0,
    'tolerance_pct': float(tolerance_pct),
    'tolerance_abs': float(tolerance_abs),
    'divergences': divergences,
  }


def _resolve_range(tenant_id: int, period_start: str | None, period_end: str | None) -> tuple[date, date, bool]:
  bounds = DB.session.execute(
    text(
      'SELECT MIN(hour)::date AS min_d, MAX(hour)::date AS max_d '
      'FROM pv.energy WHERE tenant_id = :tenant_id'
    ),
    params={'tenant_id': tenant_id},
  ).fetchone()

  if not bounds or bounds.min_d is None or bounds.max_d is None:
    today = date.today()
    s = date.fromisoformat(period_start[:10]) if period_start and period_start != '-' else today
    e = date.fromisoformat(period_end[:10]) if period_end and period_end != '-' else today
    return s, e, False

  s = date.fromisoformat(period_start[:10]) if period_start and period_start != '-' else bounds.min_d
  e = date.fromisoformat(period_end[:10]) if period_end and period_end != '-' else bounds.max_d
  if e < s:
    s, e = e, s
  return s, e, True


def _compute_forfeited_deposit(tenant_id: int, target_date: date, avg_unit_gross: Decimal | None) -> tuple[Decimal | None, str | None]:
  """Estimate forfeited deposit value from cached ``pv.energy_age`` (never netted from saving)."""
  row = DB.session.execute(
    text(
      'SELECT selected_date, in_storage, ts_first_wh '
      'FROM pv.energy_age '
      'WHERE tenant_id = :tenant_id AND selected_date <= :target_date '
      'ORDER BY selected_date DESC LIMIT 1'
    ),
    params={'tenant_id': tenant_id, 'target_date': target_date},
  ).fetchone()

  if not row or row.ts_first_wh is None:
    return None, 'Brak zapisanego wieku energii w wirtualnym magazynie (pv.energy_age).'
  if avg_unit_gross is None or avg_unit_gross <= Decimal('0'):
    return None, 'Brak taryfy do wyceny potencjalnie przepadłej energii.'

  first_ts = row.ts_first_wh.date() if isinstance(row.ts_first_wh, datetime) else row.ts_first_wh
  age_days = (row.selected_date - first_ts).days
  if age_days > 365 and row.in_storage and Decimal(str(row.in_storage)) > Decimal('0'):
    return _q2(Decimal(str(row.in_storage)) * avg_unit_gross), None
  return Decimal('0.00'), None


def compute_savings_report(
  tenant_id: int,
  period_start: str | None = None,
  period_end: str | None = None,
  deposit_coef: float | None = None,
) -> dict[str, Any]:
  """Compute audited and modelled savings report for *tenant_id*."""
  resolved_deposit = (
    float(deposit_coef)
    if deposit_coef is not None
    else float(current_app.config['SAVINGS_DEPOSIT_COEF'])
  )
  currency = str(current_app.config.get('SAVINGS_CURRENCY', 'PLN'))
  start_date, end_date, has_energy_data = _resolve_range(tenant_id, period_start, period_end)

  # Audited periods from rewritten pv.f_energy_bills_compared
  bill_money_map = {
    b.id: (b.amount_paid_net, b.amount_paid_gross)
    for b in EnergaBillsModel.query.filter_by(tenant_id=tenant_id).all()
  }
  audited_rows = DB.session.execute(
    text('SELECT * FROM pv.f_energy_bills_compared(:tenant_id)'),
    params={'tenant_id': tenant_id},
  ).fetchall()

  audited_periods: list[dict[str, Any]] = []
  audited_day_set: set[date] = set()
  for row in audited_rows:
    m = dict(row._mapping)
    ps = m['period_start'].date() if isinstance(m['period_start'], datetime) else m['period_start']
    pe = m['period_end'].date() if isinstance(m['period_end'], datetime) else m['period_end']
    if pe <= start_date or ps > end_date:
      continue
    paid_net, paid_gross = bill_money_map.get(m['id'], (None, None))
    m['amount_paid_net'] = paid_net
    m['amount_paid_gross'] = paid_gross
    m['bill_vs_estimate_gross'] = (
      _q2(Decimal(str(paid_gross)) - Decimal(str(m['costs'])))
      if paid_gross is not None and m.get('costs') is not None
      else None
    )
    audited_periods.append(m)
    cur = max(ps, start_date)
    limit_d = min(pe, end_date)
    while cur < limit_d:
      audited_day_set.add(cur)
      cur = date.fromordinal(cur.toordinal() + 1)

  # Modelled daily reconstruction computed from start of calendar year so annual
  # freeze-limit accumulation is exact even when the requested range starts mid-year.
  calc_start = date(start_date.year, 1, 1)
  raw_modelled = DB.session.execute(
    get_query_text('costs/modelled_savings'),
    params={
      'tenant_id': tenant_id,
      'period_start': calc_start.isoformat(),
      'period_end': end_date.isoformat(),
    },
  ).fetchall()

  modelled_days: list[dict[str, Any]] = []
  for r in raw_modelled:
    d = dict(r._mapping)
    if d['day'] < start_date:
      continue
    modelled_days.append(d)

  priced_days = [d for d in modelled_days if d['has_energy'] and not d['tariff_missing']]
  unavailable_days = [d for d in modelled_days if d['has_energy'] and d['tariff_missing']]
  audited_days_count = sum(1 for d in priced_days if d['day'] in audited_day_set)
  modelled_only_days_count = sum(1 for d in priced_days if d['day'] not in audited_day_set)

  # Monthly roll-up for clear per-period display
  monthly_map: dict[str, dict[str, Any]] = {}
  for d in modelled_days:
    if not d['has_energy']:
      continue
    ym = d['day'].strftime('%Y-%m')
    bucket = monthly_map.setdefault(ym, {
      'period': ym,
      'days_total': 0,
      'days_unavailable': 0,
      'kwh_nopv': Decimal('0'),
      'kwh_pv': Decimal('0'),
      'cost_without_pv_net': Decimal('0'),
      'cost_with_pv_net': Decimal('0'),
      'cost_without_pv_gross': Decimal('0'),
      'cost_with_pv_gross': Decimal('0'),
      'saving_net': Decimal('0'),
      'saving_gross': Decimal('0'),
      'confidences': set(),
      'sources': set(),
      'tariff_ids': set(),
      'is_audited': False,
    })
    bucket['days_total'] += 1
    bucket['kwh_nopv'] += d['kwh_nopv']
    bucket['kwh_pv'] += d['kwh_pv']
    if d['day'] in audited_day_set:
      bucket['is_audited'] = True
    if d['tariff_missing']:
      bucket['days_unavailable'] += 1
    else:
      bucket['cost_without_pv_net'] += d['cost_without_pv_net']
      bucket['cost_with_pv_net'] += d['cost_with_pv_net']
      bucket['cost_without_pv_gross'] += d['cost_without_pv_gross']
      bucket['cost_with_pv_gross'] += d['cost_with_pv_gross']
      bucket['saving_net'] += d['saving_net']
      bucket['saving_gross'] += d['saving_gross']
      if d['tariff_confidence']:
        bucket['confidences'].add(d['tariff_confidence'])
      if d['tariff_source']:
        bucket['sources'].add(d['tariff_source'])
      if d['tariff_id'] is not None:
        bucket['tariff_ids'].add(d['tariff_id'])

  monthly_periods: list[dict[str, Any]] = []
  for ym in sorted(monthly_map.keys()):
    b = monthly_map[ym]
    has_priced = b['days_total'] > b['days_unavailable']
    monthly_periods.append({
      'period': ym,
      'days_total': b['days_total'],
      'days_unavailable': b['days_unavailable'],
      'kwh_nopv': _q2(b['kwh_nopv']),
      'kwh_pv': _q2(b['kwh_pv']),
      'cost_without_pv_net': _q2(b['cost_without_pv_net']) if has_priced else None,
      'cost_with_pv_net': _q2(b['cost_with_pv_net']) if has_priced else None,
      'cost_without_pv_gross': _q2(b['cost_without_pv_gross']) if has_priced else None,
      'cost_with_pv_gross': _q2(b['cost_with_pv_gross']) if has_priced else None,
      'saving_net': _q2(b['saving_net']) if has_priced else None,
      'saving_gross': _q2(b['saving_gross']) if has_priced else None,
      'confidence': (
        'confirmed'
        if b['confidences'] == {'confirmed'}
        else ('assumed' if b['confidences'] else 'unavailable')
      ),
      'sources': sorted(b['sources']),
      'tariff_ids': sorted(b['tariff_ids']),
      'basis': 'audited' if b['is_audited'] else 'modelled',
    })

  total_saving_net = _q2(sum((d['saving_net'] for d in priced_days), Decimal('0'))) if priced_days else Decimal('0.00')
  total_saving_gross = _q2(sum((d['saving_gross'] for d in priced_days), Decimal('0'))) if priced_days else Decimal('0.00')
  total_nopv_gross = _q2(sum((d['cost_without_pv_gross'] for d in priced_days), Decimal('0'))) if priced_days else Decimal('0.00')
  total_pv_gross = _q2(sum((d['cost_with_pv_gross'] for d in priced_days), Decimal('0'))) if priced_days else Decimal('0.00')
  total_nopv_kwh = sum((d['kwh_nopv'] for d in priced_days), Decimal('0'))
  avg_unit_gross = (total_nopv_gross / total_nopv_kwh) if total_nopv_kwh > Decimal('0') else None

  forfeited_value, forfeited_reason = _compute_forfeited_deposit(tenant_id, end_date, avg_unit_gross)
  capacity_effect = compute_capacity_bracket_effect(priced_days)
  divergence = check_divergence(audited_periods, modelled_days)

  # Period sum check vs headline
  period_sum = _q2(sum((p['saving_gross'] for p in monthly_periods if p['saving_gross'] is not None), Decimal('0')))
  rounding_diff = _q2(total_saving_gross - period_sum)

  DB.session.commit()

  return {
    'tenant_id': tenant_id,
    'range_begin': start_date.isoformat(),
    'range_end': end_date.isoformat(),
    'computed_at': datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC'),
    'has_energy_data': has_energy_data,
    'has_priced_data': bool(priced_days),
    'currency': currency,
    'settlement_regime': 'net-metering',
    'deposit_coef': resolved_deposit,
    'total_saving_net': total_saving_net,
    'total_saving_gross': total_saving_gross,
    'total_without_pv_gross': total_nopv_gross,
    'total_with_pv_gross': total_pv_gross,
    'rounding_diff': rounding_diff,
    'audited_days': audited_days_count,
    'modelled_days': modelled_only_days_count,
    'unavailable_days': len(unavailable_days),
    'forfeited_deposit': forfeited_value,
    'forfeited_reason': forfeited_reason,
    'capacity_bracket_effect': capacity_effect,
    'divergence_check': divergence,
    'audited_periods': audited_periods,
    'monthly_periods': monthly_periods,
    'modelled_days_detail': modelled_days,
  }


def compute_cumulative_series(report: dict[str, Any]) -> list[list[list[Any]]]:
  """Return ApexCharts cumulative savings series whose final point equals ``total_saving_gross``."""
  running = Decimal('0')
  points: list[list[Any]] = []
  for d in report['modelled_days_detail']:
    if not d['has_energy'] or d['tariff_missing'] or d['saving_gross'] is None:
      continue
    running += d['saving_gross']
    ts_ms = int(datetime.combine(d['day'], datetime.min.time(), tzinfo=UTC).timestamp() * 1000)
    points.append([ts_ms, float(_q2(running))])
  return [points]


def export_savings_payload(report: dict[str, Any]) -> dict[str, Any]:
  """Serialize savings report to a reconcilable machine-readable dict."""
  periods = [
    {
      'period': p['period'],
      'basis': p['basis'],
      'days_total': p['days_total'],
      'days_unavailable': p['days_unavailable'],
      'kwh_without_pv': str(p['kwh_nopv']),
      'kwh_with_pv': str(p['kwh_pv']),
      'cost_without_pv_net': str(p['cost_without_pv_net']) if p['cost_without_pv_net'] is not None else None,
      'cost_with_pv_net': str(p['cost_with_pv_net']) if p['cost_with_pv_net'] is not None else None,
      'cost_without_pv_gross': str(p['cost_without_pv_gross']) if p['cost_without_pv_gross'] is not None else None,
      'cost_with_pv_gross': str(p['cost_with_pv_gross']) if p['cost_with_pv_gross'] is not None else None,
      'saving_net': str(p['saving_net']) if p['saving_net'] is not None else None,
      'saving_gross': str(p['saving_gross']) if p['saving_gross'] is not None else None,
      'confidence': p['confidence'],
      'sources': p['sources'],
      'tariff_ids': p['tariff_ids'],
    }
    for p in report['monthly_periods']
  ]
  return {
    'range_begin': report['range_begin'],
    'range_end': report['range_end'],
    'computed_at': report['computed_at'],
    'currency': report['currency'],
    'total_saving_net': str(report['total_saving_net']),
    'total_saving_gross': str(report['total_saving_gross']),
    'rounding_diff': str(report['rounding_diff']),
    'forfeited_deposit': str(report['forfeited_deposit']) if report['forfeited_deposit'] is not None else None,
    'forfeited_reason': report['forfeited_reason'],
    'capacity_bracket_effect': str(report['capacity_bracket_effect']) if report['capacity_bracket_effect'] is not None else None,
    'assumptions': {
      'settlement_regime': report['settlement_regime'],
      'deposit_coef': report['deposit_coef'],
      'withdrawal_limit_basis': 'annual_metered_grid_withdrawal_per_scenario',
      'fixed_charges_excluded': True,
      'audited_days': report['audited_days'],
      'modelled_days': report['modelled_days'],
      'unavailable_days': report['unavailable_days'],
    },
    'periods': periods,
  }
