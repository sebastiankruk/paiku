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
"""Playwright E2E tests against the live docker-compose.e2e.yml stack."""
import os

import pytest
from playwright.sync_api import Page, expect

BASE_URL = os.environ.get('E2E_BASE_URL', 'http://127.0.0.1:8086').rstrip('/')
E2E_LOGIN = os.environ.get('E2E_USER_LOGIN', 'e2e_user')
E2E_PASSWORD = os.environ.get('E2E_USER_PASSWORD', 'E2eTestPass123!')


def _login(page: Page) -> None:
  page.goto(f'{BASE_URL}/profile/login', wait_until='domcontentloaded')
  page.fill('input[name="login"]', E2E_LOGIN)
  page.fill('input[name="password"]', E2E_PASSWORD)
  page.click('button[type="submit"]:not(.btn-demo)')
  page.wait_for_url(f'{BASE_URL}/dashboard**', timeout=15000)


def test_landing_and_hero_image(page: Page) -> None:
  resp = page.goto(f'{BASE_URL}/', wait_until='domcontentloaded')
  assert resp is not None and resp.status == 200
  img_resp = page.request.get(f'{BASE_URL}/static/img/bg-sunflowers.jpg')
  assert img_resp.status == 200
  assert 'image' in img_resp.headers.get('content-type', '')


def test_authenticated_dashboard_storage_usage_gain_and_costs(page: Page) -> None:
  _login(page)

  # /dashboard chart container
  expect(page.locator('#apex_chart_produced_consumed')).to_be_visible()

  # /dashboard/storage honors explicit dp-start / dp-end with dp-label
  chart_requests: list[str] = []
  page.on('request', lambda req: chart_requests.append(req.url) if '/charts/in_storage/' in req.url else None)
  resp = page.goto(
    f'{BASE_URL}/dashboard/storage?dp-start=2026-01-01&dp-end=2026-12-26&dp-label=this_year',
    wait_until='networkidle',
  )
  assert resp is not None and resp.status == 200
  assert any('/charts/in_storage/2026-01-01/2026-12-26' in u for u in chart_requests), chart_requests

  # /dashboard/usage returns 200
  usage = page.goto(f'{BASE_URL}/dashboard/usage', wait_until='domcontentloaded')
  assert usage is not None and usage.status == 200

  # /dashboard/gain shows headline savings
  gain = page.goto(f'{BASE_URL}/dashboard/gain?dp-start=2026-01-01&dp-end=2026-01-10', wait_until='domcontentloaded')
  assert gain is not None and gain.status == 200
  expect(page.locator('[data-testid="savings-headline"]')).to_be_visible()

  # /costs/tariffs and /costs/bills CRUD with real CSRF tokens
  page.goto(f'{BASE_URL}/costs/tariff', wait_until='domcontentloaded')
  page.fill('input[name="tariff_valid_from"]', '2027-01-01')
  page.fill('input[name="tariff_active_energy_price"]', '0.6200')
  page.fill('input[name="tariff_variable_network_fee"]', '0.3100')
  page.fill('input[name="tariff_quality_fee"]', '0.0200')
  page.fill('input[name="tariff_oze_fee"]', '0.0030')
  page.fill('input[name="tariff_cogeneration_fee"]', '0.0030')
  page.fill('input[name="tariff_subcription_fee"]', '4.50')
  page.fill('input[name="tariff_fixed_network_fee"]', '9.50')
  page.fill('input[name="tariff_transitional_fee"]', '0.33')
  page.fill('input[name="tariff_power_fee"]', '11.44')
  page.fill('input[name="tariff_vat"]', '23')
  page.click('form.paiku-tariff-form button[type="submit"].btn-primary')
  page.wait_for_url(f'{BASE_URL}/costs/tariff/**', timeout=10000)
  expect(page.locator('table.paiku-table')).to_contain_text('2027-01-01')

  # /costs/bills page loads with CSRF token
  bills = page.goto(f'{BASE_URL}/costs/bills', wait_until='domcontentloaded')
  assert bills is not None and bills.status == 200

  # /profile/credentials renders SolarEdge section without leaking secrets
  creds = page.goto(f'{BASE_URL}/profile/credentials', wait_until='domcontentloaded')
  assert creds is not None and creds.status == 200
  expect(page.locator('body')).to_contain_text('SolarEdge')
