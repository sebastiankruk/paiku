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
"""Tests for the cost-and-savings engine, seed loader, SQL functions, and /dashboard/gain."""
import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text

from app.costs_engine import (
  DEFAULT_SEED_PATH,
  TariffSeedError,
  check_divergence,
  compute_savings_report,
  export_savings_payload,
  load_tariffs_seed,
  validate_seed_entries,
)
from app.fn import print_currency
from app.models import DB
from app.models.costs import EnergaBillsModel, EnergaTariffModel
from app.models.pv import EnergyAge, EnergyModel
from app.models.tenant import PowerModel
from tests.conftest import csrf_token_for

REPO_ROOT = Path(__file__).resolve().parent.parent


def _add_tariff(tenant_id, vf, vt=None, *, active=0.5, var=0.2, qual=0.01, oze=0.002, cogen=0.003,
                sub=3.0, fixed=6.0, trans=0.3, power=10.0, vat=23, freeze=None, over_e=None,
                over_d=None, source='user', confidence='confirmed'):
  t = EnergaTariffModel(
    tenant_id=tenant_id,
    valid_from=vf,
    valid_to=vt,
    settlement_regime='net-metering',
    active_energy_price=active,
    variable_network_fee=var,
    quality_fee=qual,
    oze_fee=oze,
    cogeneration_fee=cogen,
    subcription_fee=sub,
    fixed_network_fee=fixed,
    transitional_fee=trans,
    power_fee=power,
    vat=vat,
    freeze_limit_kwh=Decimal(str(freeze)) if freeze is not None else None,
    over_limit_energy_price=Decimal(str(over_e)) if over_e is not None else None,
    over_limit_distribution_price=Decimal(str(over_d)) if over_d is not None else None,
    source=source,
    confidence=confidence,
  )
  DB.session.add(t)
  DB.session.commit()
  return t


def _add_energy_day(tenant_id, day_dt, consumed, from_energa, pv_produced=10.0, self_consumed=3.0, from_storage=0.0):
  row = EnergyModel(
    tenant_id=tenant_id,
    hour=day_dt,
    pv_produced=pv_produced,
    en_sent=max(0.0, pv_produced - self_consumed),
    en_received=from_energa,
    self_consumed=self_consumed,
    consumed=consumed,
    en_stored=max(0.0, pv_produced - self_consumed) * 0.8,
    in_storage=0.0,
    consumed_from_storage=from_storage,
    consumed_from_energa=from_energa,
  )
  DB.session.add(row)
  DB.session.commit()


def test_no_hardcoded_deposit_coefficient_in_sql_functions():
  """Guard against bare 0.8 deposit coefficient literals returning in SQL functions."""
  for sql_file in (
    REPO_ROOT / 'setup' / 'db' / 'functions' / 'pv' / 'f_energy.ddl.sql',
    REPO_ROOT / 'setup' / 'db' / 'functions' / 'pv' / 'f_energa_storage.ddl.sql',
  ):
    content = sql_file.read_text(encoding='utf-8')
    assert not re.search(r'(?<![0-9.])0\.8(?![0-9])', content), f'Hardcoded 0.8 found in {sql_file}'


def test_seed_dataset_valid_and_has_provenance_and_no_network_fetch():
  entries = json.loads(DEFAULT_SEED_PATH.read_text(encoding='utf-8'))
  validated = validate_seed_entries(entries)
  assert len(validated) >= 7
  for entry in validated:
    assert entry['source'] == 'seed'
    assert entry['source_url'].startswith('https://')
    assert entry['vat_reasoning']
    assert entry['confidence'] in ('assumed', 'confirmed')
  # Confirm VAT shield 2022-02..12 is 5%
  shield = [e for e in validated if e['valid_from'] == '2022-02-01'][0]
  assert shield['vat'] == 5

  # No tariff scraping/remote fetch anywhere in app/
  allowed_seed_refs = {'app/costs_engine.py', 'app/cli/data/__init__.py'}
  for py_file in (REPO_ROOT / 'app').rglob('*.py'):
    rel = py_file.relative_to(REPO_ROOT).as_posix()
    text_body = py_file.read_text(encoding='utf-8').lower()
    assert 'tariffs_seed.json' not in text_body or rel in allowed_seed_refs
    assert 'ure.gov.pl' not in text_body


def test_seed_validation_rejects_bad_entries():
  base = json.loads(DEFAULT_SEED_PATH.read_text(encoding='utf-8'))[0]

  missing_comp = dict(base)
  missing_comp.pop('active_energy_price')
  with pytest.raises(TariffSeedError, match='active_energy_price'):
    validate_seed_entries([missing_comp])

  inverted = dict(base, valid_from='2025-05-01', valid_to='2025-04-01')
  with pytest.raises(TariffSeedError, match='inverted validity window'):
    validate_seed_entries([inverted])

  missing_over = dict(base, freeze_limit_kwh=2000, over_limit_energy_price=None)
  with pytest.raises(TariffSeedError, match='over_limit_energy_price'):
    validate_seed_entries([missing_over])


def test_seed_loader_idempotent_and_preserves_user_edits(flask_app, tenant_user):
  with flask_app.app_context():
    _add_tariff(
      tenant_user['tenant_id'],
      datetime(2023, 1, 1),
      datetime(2023, 12, 31),
      active=0.9999,
      source='user',
      confidence='confirmed',
    )
    first = load_tariffs_seed(tenant_id=tenant_user['tenant_id'])
    assert first['inserted'] >= 6
    assert first['skipped'] == 1
    assert any('user-edited' in r for r in first['reasons'])

    # Confirm user edit was untouched
    user_row = EnergaTariffModel.query.filter_by(
      tenant_id=tenant_user['tenant_id'], valid_from=datetime(2023, 1, 1)
    ).first()
    assert pytest.approx(user_row.active_energy_price, abs=1e-4) == 0.9999
    assert user_row.source == 'user'

    # Null freeze limit stays NULL (not 0)
    row_2025 = EnergaTariffModel.query.filter_by(
      tenant_id=tenant_user['tenant_id'], valid_from=datetime(2025, 1, 1)
    ).first()
    assert row_2025.freeze_limit_kwh is None

    # Second run inserts nothing
    second = load_tariffs_seed(tenant_id=tenant_user['tenant_id'])
    assert second['inserted'] == 0
    assert second['skipped'] == first['inserted'] + first['skipped']


def test_bills_compared_splits_tariff_boundary_and_apportions_fixed_by_days(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    # Remove tenant.power to verify LEFT JOIN still returns rows
    PowerModel.query.filter_by(tenant_id=tid).delete()
    DB.session.commit()

    # 10-day bill spanning 2024-06-29..2024-07-09 (2 days on tariff A, 8 days on tariff B)
    # Put MOST energy on the 2-day fragment to prove fixed fees are apportioned by DAYS (2/10, 8/10).
    _add_tariff(tid, datetime(2024, 1, 1), datetime(2024, 6, 30), active=0.5, var=0.0, qual=0.0, oze=0.0, cogen=0.0, sub=100.0, fixed=0.0, trans=0.0, power=0.0, vat=0)
    _add_tariff(tid, datetime(2024, 7, 1), datetime(2024, 12, 31), active=1.0, var=0.0, qual=0.0, oze=0.0, cogen=0.0, sub=200.0, fixed=0.0, trans=0.0, power=0.0, vat=0)

    _add_energy_day(tid, datetime(2024, 6, 29, 10), consumed=90.0, from_energa=90.0)
    _add_energy_day(tid, datetime(2024, 7, 2, 10), consumed=10.0, from_energa=10.0)

    bill = EnergaBillsModel(
      tenant_id=tid,
      period_start=datetime(2024, 6, 29),
      period_end=datetime(2024, 7, 9),
      periods_count=1,
      consumed_in_total=100.0,
      consumed_from_energa=100.0,
      positive_balance_sum=100.0,
      active_energy_excise=0.0,
      amount_paid_net=Decimal('180.00'),
      amount_paid_gross=Decimal('180.00'),
    )
    DB.session.add(bill)
    DB.session.commit()

    rows = DB.session.execute(
      text('SELECT * FROM pv.f_energy_bills_compared(:tid)'),
      params={'tid': tid},
    ).fetchall()
    assert len(rows) == 1
    r = rows[0]._mapping
    assert r['peak_value'] is None  # LEFT JOIN tenant.power works
    # 2/10 * 100 + 8/10 * 200 = 20 + 160 = 180 (independent of 90/10 energy split!)
    assert pytest.approx(r['per_period_costs'], abs=0.01) == 180.0
    # Ensure function definition does not call pv.f_energy per bill row
    func_def = DB.session.execute(
      text("SELECT prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname='pv' AND p.proname='f_energy_bills_compared'")
    ).scalar()
    assert 'f_energy(' not in func_def


def test_modelled_savings_freeze_limit_crossing_year_reset_and_missing_tariff(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    # 2023 freeze limit = 100 kWh; base=1.0 PLN/kWh, over=2.0 PLN/kWh, VAT=0%
    _add_tariff(
      tid, datetime(2023, 1, 1), datetime(2023, 12, 31),
      active=1.0, var=0.0, qual=0.0, oze=0.0, cogen=0.0,
      sub=0.0, fixed=0.0, trans=0.0, power=0.0, vat=0,
      freeze=100, over_e=2.0, over_d=0.0,
    )
    # 2024 tariff with limit 100 kWh (proves calendar-year reset!)
    _add_tariff(
      tid, datetime(2024, 1, 1), datetime(2024, 1, 10),
      active=1.0, var=0.0, qual=0.0, oze=0.0, cogen=0.0,
      sub=0.0, fixed=0.0, trans=0.0, power=0.0, vat=0,
      freeze=100, over_e=2.0, over_d=0.0,
    )
    # Intentionally leave 2024-01-11..2024-01-12 without tariff!

    # Day 1: 0 withdrawal with PV (100% covered day!), 60 kWh consumed without PV -> saving = 60
    _add_energy_day(tid, datetime(2023, 6, 1, 12), consumed=60.0, from_energa=0.0)
    # Day 2: crosses 100 kWh mid-day for no-PV (60+70=130 -> 40 under @1 + 30 over @2 = 100), PV stays under (20 @1 = 20) -> saving = 80
    _add_energy_day(tid, datetime(2023, 6, 2, 12), consumed=70.0, from_energa=20.0)
    # Day 3 in 2024: reset to 0 cum -> 50 kWh no-PV @1, 0 PV -> saving = 50
    _add_energy_day(tid, datetime(2024, 1, 5, 12), consumed=50.0, from_energa=0.0)
    # Day 4 in 2024 (no tariff): MUST be unavailable (NULL), never priced at neighbor!
    _add_energy_day(tid, datetime(2024, 1, 12, 12), consumed=40.0, from_energa=10.0)

    report = compute_savings_report(tid, '2023-06-01', '2024-01-12')
    assert report['has_energy_data'] is True
    assert report['unavailable_days'] == 1
    assert report['total_saving_gross'] == Decimal('190.00')  # 60 + 80 + 50
    assert report['forfeited_deposit'] is None
    assert report['forfeited_reason']

    # Divergence check detects real discrepancy
    bad_div = check_divergence(
      [{'id': 99, 'period_start': datetime(2023, 6, 1), 'period_end': datetime(2023, 6, 3), 'pv_gain': 10.0}],
      report['modelled_days_detail'],
    )
    assert bad_div['within_tolerance'] is False
    assert bad_div['divergences'][0]['bill_id'] == 99

    # Export reconciles with headline
    payload = export_savings_payload(report)
    ext_sum = sum(Decimal(p['saving_gross']) for p in payload['periods'] if p['saving_gross'] is not None)
    assert ext_sum == Decimal(payload['total_saving_gross'])

    # Adding stale energy_age reports forfeited deposit separately without reducing headline
    DB.session.add(EnergyAge(
      tenant_id=tid,
      selected_date=datetime(2024, 1, 12).date(),
      in_storage=10.0,
      ts_first_wh=datetime(2022, 1, 1),
    ))
    DB.session.commit()
    report_with_age = compute_savings_report(tid, '2023-06-01', '2024-01-12')
    assert report_with_age['forfeited_deposit'] is not None
    assert report_with_age['forfeited_deposit'] > Decimal('0')
    assert report_with_age['total_saving_gross'] == Decimal('190.00')


def test_currency_formatter_and_gain_page_and_flag(flask_app, auth_client, tenant_user):
  with flask_app.app_context():
    assert '-' in print_currency(Decimal('-1234.50'))
    large = print_currency(Decimal('1234567.89'))
    assert 'e+' not in large.lower()
    assert '89' in large

    # No data state is distinct from zero savings
    resp_empty = auth_client.get('/dashboard/gain')
    assert resp_empty.status_code == 200
    assert 'data-state="no-data"' in resp_empty.get_data(as_text=True)

    tid = tenant_user['tenant_id']
    _add_tariff(tid, datetime(2025, 1, 1), None, active=0.8, var=0.2, qual=0.0, oze=0.0, cogen=0.0, vat=0)
    _add_energy_day(tid, datetime(2025, 5, 1, 12), consumed=100.0, from_energa=25.0)

    resp = auth_client.get('/dashboard/gain?dp-start=2025-05-01&dp-end=2025-05-01')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'savings-headline' in html
    assert '75,00' in html or '75.00' in html

    chart_data = auth_client.get('/charts/cumulative_savings/2025-05-01/2025-05-01').get_json()
    assert chart_data[0][-1][1] == pytest.approx(75.0, abs=0.01)

    export_data = auth_client.get('/dashboard/gain/export?dp-start=2025-05-01&dp-end=2025-05-01').get_json()
    assert export_data['total_saving_gross'] == '75.00'

    # Feature flag disables page without touching data
    flask_app.config['SAVINGS_ENABLED'] = False
    try:
      assert auth_client.get('/dashboard/gain').status_code == 404
      assert auth_client.get('/charts/cumulative_savings/2025-05-01/2025-05-01').status_code == 404
    finally:
      flask_app.config['SAVINGS_ENABLED'] = True
    assert EnergyModel.query.filter_by(tenant_id=tid).count() == 1
