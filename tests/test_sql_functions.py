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
"""Real PostgreSQL 18 tests for pv.* SQL functions."""
from datetime import datetime

import pytest
from sqlalchemy import text

from app.models import DB
from app.models.pv import EnergaModel, EnergaStorageModel, EnergyAge, EnergyModel, SolarEdgeModel
from app.models.tenant import PowerModel


def test_energa_combined_storage_energy_and_stats_functions(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    # Override tenant.power with a pre-2022 and post-2022 window
    PowerModel.query.filter_by(tenant_id=tid).delete()
    DB.session.add_all([
      PowerModel(tenant_id=tid, peak_value=5.0, vstorage_coef=0.8, valid_from=datetime(2022, 1, 1), valid_to=datetime(2022, 12, 31)),
      PowerModel(tenant_id=tid, peak_value=12.0, vstorage_coef=0.7, valid_from=datetime(2023, 1, 1), valid_to=None),
    ])
    # Pre-2022-04-01 sample + post-2022-04-01 sample + 2023 sample
    DB.session.add_all([
      EnergaModel(tenant_id=tid, ts=datetime(2022, 3, 15, 10), zone_1=10.0, estimated=False, producer=True),
      EnergaModel(tenant_id=tid, ts=datetime(2022, 3, 15, 10), zone_1=4.0, estimated=False, producer=False),
      EnergaModel(tenant_id=tid, ts=datetime(2022, 5, 1, 10), zone_1=10.0, estimated=False, producer=True),
      EnergaModel(tenant_id=tid, ts=datetime(2022, 5, 1, 10), zone_1=2.0, estimated=False, producer=False),
      EnergaModel(tenant_id=tid, ts=datetime(2023, 6, 1, 10), zone_1=10.0, estimated=False, producer=True),
      EnergaModel(tenant_id=tid, ts=datetime(2023, 6, 1, 10), zone_1=1.0, estimated=False, producer=False),
      SolarEdgeModel(tenant_id=tid, ts=datetime(2022, 3, 15, 10), value=12.0),
      SolarEdgeModel(tenant_id=tid, ts=datetime(2022, 5, 1, 10), value=11.0),
      SolarEdgeModel(tenant_id=tid, ts=datetime(2023, 6, 1, 10), value=11.0),
    ])
    DB.session.commit()

    combined = DB.session.execute(
      text('SELECT * FROM pv.f_energa_combined(:tid) ORDER BY hour ASC'), {'tid': tid}
    ).fetchall()
    assert len(combined) == 3

    storage = DB.session.execute(
      text('SELECT * FROM pv.f_energa_storage(:tid, :coef) ORDER BY hour ASC'), {'tid': tid, 'coef': 0.8}
    ).fetchall()
    assert len(storage) == 3
    # Row 2 (2022-05-01, surplus 8, coef 0.8 -> 6.4 in storage)
    assert pytest.approx(storage[1]._mapping['in_storage'], abs=0.01) == 6.4
    # Row 3 (2023-06-01, surplus 9, coef 0.7 -> 6.4 + 6.3 = 12.7 in storage)
    assert pytest.approx(storage[2]._mapping['in_storage'], abs=0.01) == 12.7

    energy = DB.session.execute(
      text('SELECT * FROM pv.f_energy(:tid, :coef) ORDER BY hour ASC'), {'tid': tid, 'coef': 0.8}
    ).fetchall()
    assert len(energy) == 3
    assert pytest.approx(energy[0]._mapping['en_stored'], abs=0.01) == 8.0

    # Check explicit override coef works when passed without relying on hardcoded 0.8
    energy_override = DB.session.execute(
      text('SELECT * FROM pv.f_energy(:tid, :coef) ORDER BY hour ASC'), {'tid': tid, 'coef': 0.5}
    ).fetchall()
    assert pytest.approx(energy_override[0]._mapping['en_stored'], abs=0.01) == 5.0

    # Populate pv.energy & pv.energa_storage & pv.energy_age to exercise stats/age/sync functions
    DB.session.add(EnergaStorageModel(
      tenant_id=tid, hour=datetime(2023, 6, 1, 10), produced=10.0, consumed=1.0,
      period_produced=10.0, period_consumed=1.0, acc_produced=10.0, acc_consumed=1.0,
      in_storage=6.3, consumed_from_storage=0.0, consumed_from_energa=0.0, rn=1,
    ))
    DB.session.add(EnergyModel(
      tenant_id=tid, hour=datetime(2023, 6, 1, 10), pv_produced=11.0, en_sent=10.0,
      en_received=1.0, self_consumed=1.0, consumed=2.0, en_stored=7.0,
      in_storage=6.3, consumed_from_storage=0.0, consumed_from_energa=0.0,
    ))
    DB.session.add(EnergyAge(
      tenant_id=tid, selected_date=datetime(2023, 6, 1).date(), in_storage=6.3,
      ts_first_wh=datetime(2023, 5, 1, 10),
    ))
    DB.session.commit()

    stats = DB.session.execute(
      text('SELECT * FROM pv.f_get_tenant_stats(:tid, :s, :e)'),
      {'tid': tid, 's': '2023-01-01', 'e': '2023-12-31'},
    ).fetchone()
    assert stats is not None

    age_row = DB.session.execute(
      text('SELECT * FROM pv.f_get_energy_age(:tid, :d)'),
      {'tid': tid, 'd': '2023-06-01'},
    ).fetchone()
    assert age_row is not None

    sync_row = DB.session.execute(
      text('SELECT * FROM pv.f_check_sync(:tid)'), {'tid': tid}
    ).fetchone()
    assert sync_row is not None


def test_date_helpers_first_last_month_diff_and_trunc(flask_app):
  with flask_app.app_context():
    fl = DB.session.execute(
      text("SELECT public.f_first(v), public.f_last(v) FROM (VALUES (10), (20), (30)) AS t(v)")
    ).fetchone()
    assert fl == (10, 30)

    md = DB.session.execute(
      text("SELECT public.f_month_diff('2026-01-01'::date, '2026-04-01'::date)")
    ).scalar()
    assert md == 3

    trunc_hour = DB.session.execute(
      text("SELECT pv.f_date_trunc('2026-01-02 14:45:00'::timestamp, '2026-01-01', '2026-01-04')")
    ).scalar()
    assert trunc_hour == datetime(2026, 1, 2, 14, 0, 0)

    trunc_month = DB.session.execute(
      text("SELECT pv.f_date_trunc('2024-05-17 14:45:00'::timestamp, '2022-01-01', '2026-12-31')")
    ).scalar()
    assert trunc_month == datetime(2024, 5, 1, 0, 0, 0)
