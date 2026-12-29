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
"""Tests for Energa scraper parsing and log redaction using mocked mechanize HTML."""
import json
import logging
from unittest.mock import MagicMock, patch

from bs4 import BeautifulSoup

from app.ingest.energa import EnergaAPI
from app.ingest.energa.scraper import WebScraper

LOGIN_PAGE_HTML = '<html><body><form id="loginForm"><input name="_antixsrf" value="tok123"/></form></body></html>'
LOGGED_IN_HTML = (
  '<html><body><select id="meterSelectF"><option value="16295163">Main</option></select></body></html>'
)
CAPTCHA_HTML = '<html><body><img name="captcha" src="/cap.png"/></body></html>'


def test_web_scraper_helpers():
  login_soup = BeautifulSoup(LOGIN_PAGE_HTML, 'html5lib')
  assert WebScraper.get_xrf_token(login_soup) == 'tok123'
  assert WebScraper.is_logged_in(login_soup) is False
  assert WebScraper.is_captcha_shown(login_soup) is False

  ok_soup = BeautifulSoup(LOGGED_IN_HTML, 'html5lib')
  assert WebScraper.is_logged_in(ok_soup) is True
  assert WebScraper.is_captcha_shown(ok_soup) is False

  cap_soup = BeautifulSoup(CAPTCHA_HTML, 'html5lib')
  assert WebScraper.is_captcha_shown(cap_soup) is True


def test_energa_api_load_data_parses_measures_and_redacts_logs(caplog):
  payload = json.dumps({
    'response': {
      'mainChart': [
        {
          'tm': 1704067200000,
          'zones': [1.234, 0.567, 0.0],
          'tarAvg': 0.901,
          'est': False,
        }
      ]
    }
  })

  with (
    patch.object(WebScraper, '__init__', return_value=None),
    patch.object(WebScraper, 'clear_cookies', return_value=None),
    patch.object(WebScraper, 'load', side_effect=[BeautifulSoup(LOGIN_PAGE_HTML, 'html5lib'), payload]),
    patch.object(WebScraper, 'submit_form', return_value=BeautifulSoup(LOGGED_IN_HTML, 'html5lib')),
  ):
    with caplog.at_level(logging.DEBUG):
      api = EnergaAPI('secret_user@example.com', 'SuperSecretEnergaPass!', tenant_uuid='t-1')
      assert api.is_ready() is True
      rows = api.load_data('2024-01-01', is_producer=False)

  assert len(rows) == 1
  assert rows[0]['zone_1'] == 1.234
  assert rows[0]['zone_2'] == 0.567
  assert rows[0]['tariff_avg'] == 0.901
  assert rows[0]['producer'] is False
  assert rows[0]['ts'].tzinfo is None

  # Logs must never leak password or raw consumption meter values
  log_text = caplog.text
  assert 'SuperSecretEnergaPass!' not in log_text
  assert '1.234' not in log_text
  assert '0.567' not in log_text
