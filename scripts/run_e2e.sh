#!/usr/bin/env bash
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
#
# Run Playwright E2E tests against the isolated docker-compose.e2e.yml stack.
set -euo pipefail

COMPOSE_PROJECT="${E2E_COMPOSE_PROJECT:-paiku-e2e}"
COMPOSE_FILE="docker-compose.e2e.yml"
E2E_PORT="${E2E_WEB_PORT:-8086}"
BASE_URL="http://127.0.0.1:${E2E_PORT}"
PYTHON="${E2E_PYTHON:-.venv/bin/python}"
PYTEST="${E2E_PYTEST:-.venv/bin/pytest}"

cleanup() {
  docker compose -p "${COMPOSE_PROJECT}" -f "${COMPOSE_FILE}" down -v --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

cleanup
docker compose -p "${COMPOSE_PROJECT}" -f "${COMPOSE_FILE}" up -d --build

echo "Waiting for ${BASE_URL}/healthz ..."
for _ in $(seq 1 40); do
  if curl -fsS "${BASE_URL}/healthz" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
curl -fsS "${BASE_URL}/healthz" >/dev/null

echo "Seeding E2E user, tariff, and energy rows ..."
docker compose -p "${COMPOSE_PROJECT}" -f "${COMPOSE_FILE}" exec -T web python - <<'PYEOF'
from datetime import datetime, timedelta
from decimal import Decimal
import uuid

from app import create_app
from app.models import DB
from app.models.costs import EnergaTariffModel
from app.models.pv import EnergaStorageModel, EnergyAge, EnergyModel
from app.models.tenant import PowerModel, ProfileModel, UserModel

app, _ = create_app(init_db=False)
with app.app_context():
  tenant = ProfileModel(
    tenant_uuid=str(uuid.uuid4()),
    active_since=datetime(2025, 1, 1),
    is_demo=False,
  )
  DB.session.add(tenant)
  DB.session.flush()

  DB.session.add(PowerModel(
    tenant_id=tenant.id,
    peak_value=6.0,
    vstorage_coef=0.8,
    valid_from=datetime(2022, 1, 1),
  ))
  user = UserModel(
    tenant_id=tenant.id,
    email='e2e@example.com',
    login='e2e_user',
    is_admin=True,
    is_disabled=False,
  )
  user.set_password('E2eTestPass123!')
  DB.session.add(user)

  DB.session.add(EnergaTariffModel(
    tenant_id=tenant.id,
    valid_from=datetime(2026, 1, 1),
    valid_to=None,
    settlement_regime='net-metering',
    active_energy_price=0.50,
    variable_network_fee=0.30,
    quality_fee=0.02,
    oze_fee=0.003,
    cogeneration_fee=0.003,
    subcription_fee=4.00,
    fixed_network_fee=9.00,
    transitional_fee=0.33,
    power_fee=11.00,
    vat=23,
    source='user',
    confidence='confirmed',
  ))

  start = datetime(2026, 1, 1, 12)
  for i in range(10):
    ts = start + timedelta(days=i)
    DB.session.add(EnergaStorageModel(
      tenant_id=tenant.id, hour=ts, produced=10.0, consumed=4.0,
      period_produced=10.0, period_consumed=4.0, acc_produced=10.0 * (i + 1),
      acc_consumed=4.0 * (i + 1), in_storage=4.8 * (i + 1),
      consumed_from_storage=0.0, consumed_from_energa=0.0, rn=i + 1,
    ))
    DB.session.add(EnergyModel(
      tenant_id=tenant.id, hour=ts, pv_produced=12.0, en_sent=10.0, en_received=4.0,
      self_consumed=2.0, consumed=6.0, en_stored=8.0, in_storage=4.8 * (i + 1),
      consumed_from_storage=0.0, consumed_from_energa=1.0,
    ))

  DB.session.add(EnergyAge(
    tenant_id=tenant.id,
    selected_date=datetime(2026, 1, 10).date(),
    in_storage=48.0,
    ts_first_wh=datetime(2026, 1, 1, 12),
  ))
  DB.session.commit()
  print('Seeded E2E user e2e_user')
PYEOF

if [ ! -x "${PYTHON}" ]; then
  PYTHON="python3"
fi
if [ ! -x "${PYTEST}" ]; then
  PYTEST="pytest"
fi

E2E_BASE_URL="${BASE_URL}" "${PYTEST}" --noconftest tests/e2e -v
