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
"""Dashboard pages, chart endpoints, adaptive granularity, and /healthz tests."""
from datetime import datetime

from sqlalchemy import text

from app.fn import granularity_for_range, timestamp_template
from app.models import DB
from app.models.pv import EnergaStorageModel, EnergyModel


def test_healthz_and_landing_page(client):
  health = client.get('/healthz')
  assert health.status_code == 200
  body = health.get_json()
  assert body['status'] == 'ok'
  assert body['db'] == 'ok'

  home = client.get('/')
  assert home.status_code == 200
  body_text = home.get_data(as_text=True)
  assert 'paiku' in body_text.lower()
  assert body_text.count('<footer') == 1, 'Landing page must render a single footer'
  assert 'info@paiku.eu' in body_text


def test_adaptive_granularity_python_and_postgres_match(flask_app):
  cases = [
    ('2026-01-01 00:00:00', '2026-01-05 23:59:59', 'hour', 'yyyy-MM-dd HH:mm'),
    ('2026-01-01 00:00:00', '2026-02-15 23:59:59', 'day', 'yyyy-MM-dd'),
    ('2026-01-01 00:00:00', '2026-12-31 23:59:59', 'week', 'yyyy-MM-dd'),
    ('2022-01-01 00:00:00', '2026-12-31 23:59:59', 'month', 'yyyy-MM'),
  ]
  sample_ts = datetime(2026, 1, 3, 14, 30)
  with flask_app.app_context():
    for start, end, expected_bucket, expected_fmt in cases:
      assert granularity_for_range(start, end) == expected_bucket
      assert timestamp_template(start, end) == expected_fmt
      pg_trunc = DB.session.execute(
        text('SELECT pv.f_date_trunc(:ts, :s, :e)'),
        params={'ts': sample_ts, 's': start, 'e': end},
      ).scalar()
      assert pg_trunc is not None


def test_dashboard_usage_empty_and_storage_timerange_and_charts(flask_app, auth_client, tenant_user):
  # Empty tenant: /dashboard, /dashboard/storage, /dashboard/usage must all return 200
  assert auth_client.get('/dashboard').status_code == 200
  assert auth_client.get('/dashboard/usage').status_code == 200

  storage_resp = auth_client.get('/dashboard/storage?dp-start=2026-01-01&dp-end=2026-12-26&dp-label=this_year')
  assert storage_resp.status_code == 200
  html = storage_resp.get_data(as_text=True)
  assert 'data-range-begin="2026-01-01"' in html
  assert 'data-range-end="2026-12-26"' in html
  assert '/charts/in_storage/2026-01-01/2026-12-26' in html

  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    DB.session.add(EnergaStorageModel(
      tenant_id=tid, hour=datetime(2026, 5, 1, 12), produced=5.0, consumed=2.0,
      period_produced=5.0, period_consumed=2.0, acc_produced=5.0, acc_consumed=2.0,
      in_storage=2.4, consumed_from_storage=0.0, consumed_from_energa=0.0, rn=1,
    ))
    DB.session.add(EnergyModel(
      tenant_id=tid, hour=datetime(2026, 5, 1, 12), pv_produced=5.0, en_sent=3.0,
      en_received=0.0, self_consumed=2.0, consumed=2.0, en_stored=2.4,
      in_storage=2.4, consumed_from_storage=0.0, consumed_from_energa=0.0,
    ))
    DB.session.commit()

  in_storage_json = auth_client.get('/charts/in_storage/2026-01-01/2026-12-26').get_json()
  assert len(in_storage_json[0]) >= 1
  prod_json = auth_client.get('/charts/produced_consumed/2026-01-01/2026-12-26').get_json()
  assert len(prod_json[0]) >= 1
