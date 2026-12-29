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
"""Performance tests: zero-SQL render(), composite indexes, and dashboard latency budget."""
import time
from datetime import datetime, timedelta

from sqlalchemy import event, text

from app.fn import render
from app.models import DB
from app.models.costs import EnergaTariffModel
from app.models.pv import EnergyModel

EXPECTED_INDEXES = {
  'ix_pv_solaredge_tenant_ts',
  'ix_pv_energa_tenant_ts_prod',
  'ix_pv_energa_storage_tenant_hour',
  'ix_pv_energy_tenant_hour',
  'ix_pv_energy_age_tenant_date',
  'ix_pv_energy_storage_daily_tenant_day',
  'ix_costs_bills_tenant_start',
  'ix_costs_tariff_tenant_from',
  'ix_task_sync_tenant_create',
}


def test_render_issues_zero_sql_queries(flask_app):
  sql_calls = []

  def _count_sql(conn, cursor, statement, parameters, context, executemany):
    sql_calls.append(statement)

  with flask_app.app_context():
    event.listen(DB.engine, 'before_cursor_execute', _count_sql)
    try:
      with flask_app.test_request_context('/'):
        html = render('index.html', path='/', body_id='page-top')
        assert 'paiku' in html.lower()
    finally:
      event.remove(DB.engine, 'before_cursor_execute', _count_sql)

  assert sql_calls == [], f'render() must execute 0 SQL queries, ran: {sql_calls}'


def test_all_composite_tenant_indexes_exist(flask_app):
  with flask_app.app_context():
    present = set(
      DB.session.execute(
        text("SELECT indexname FROM pg_indexes WHERE schemaname IN ('pv', 'costs', 'task')")
      ).scalars().all()
    )
  missing = EXPECTED_INDEXES - present
  assert not missing, f'Missing composite indexes: {sorted(missing)}'


def test_dashboard_routes_within_latency_budget(flask_app, auth_client, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    DB.session.add(EnergaTariffModel(
      tenant_id=tid, valid_from=datetime(2025, 1, 1), active_energy_price=0.5,
      variable_network_fee=0.2, quality_fee=0.01, oze_fee=0.002, cogeneration_fee=0.003,
      subcription_fee=3.0, fixed_network_fee=6.0, transitional_fee=0.3, power_fee=10.0, vat=23,
    ))
    start = datetime(2025, 1, 1, 12)
    rows = [
      EnergyModel(
        tenant_id=tid, hour=start + timedelta(days=i), pv_produced=10.0, en_sent=6.0,
        en_received=2.0, self_consumed=4.0, consumed=6.0, en_stored=4.8,
        in_storage=10.0, consumed_from_storage=1.0, consumed_from_energa=1.0,
      )
      for i in range(180)
    ]
    DB.session.bulk_save_objects(rows)
    DB.session.commit()

  for url in (
    '/dashboard',
    '/dashboard/storage?dp-start=2025-01-01&dp-end=2025-06-30',
    '/dashboard/usage?dp-start=2025-01-01&dp-end=2025-06-30',
    '/dashboard/gain?dp-start=2025-01-01&dp-end=2025-06-30',
  ):
    t0 = time.perf_counter()
    resp = auth_client.get(url)
    elapsed = time.perf_counter() - t0
    assert resp.status_code == 200, f'{url} returned {resp.status_code}'
    assert elapsed < 1.0, f'{url} took {elapsed:.3f}s (> 1.0s budget)'
