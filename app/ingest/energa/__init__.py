#!/usr/bin/env python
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
ingest/energa/__init__.py

Top level file for the Energa ingest module.
"""

import json
import logging
import urllib
from datetime import UTC, date, datetime
from datetime import timezone as dt_timezone
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

import mechanize
from mechanize import Browser

from .scraper import WebScraper

ENERGA_API_URL = 'https://mojlicznik.energa-operator.pl'
ENERGA_API_LOGIN_URL = f'{ENERGA_API_URL}/dp/UserLogin.do'
ENERGA_HISTORICAL_DATA_URL = f'{ENERGA_API_URL}/dp/resources/chart'

class EnergaAPI:
  """This is a new implementation of library that can communicate with an informal "Energa API",
  i.e., via web scraping.
  The API is used to get production and consumption data from the Energa website.
  """

  def __init__(self, login, password, tenant_uuid=None):
    self._login = login
    self._password = password
    self._tenant_uuid = tenant_uuid

    self._meter_point_id = None
    self._scraper = WebScraper()
    self._is_ready = self._auth()

  def is_ready(self) -> bool:
    """
    Check if the instance is ready.

    Returns:
      bool: True if the instance is ready, False otherwise.
    """
    return self._is_ready

  def load_data(self, day: str, is_producer: bool):
    """Loads data from MojLicznik.Energa-Operator API simluating AJAX call

      # Request URL: https://mojlicznik.energa-operator.pl/dp/resources/chart?mainChartDate=1577833200000&type=DAY&meterPoint=16295163&mo=A%2B
      # Accept: application/json, text/javascript, */*; q=0.01
      # Accept-Encoding: gzip, deflate, br
      # Accept-Language: en-US,en;q=0.9,pl-PL;q=0.8,pl;q=0.7,es-ES;q=0.6,es;q=0.5,de-DE;q=0.4,de;q=0.3
      # Connection: keep-alive
      # Cookie: ENERGA_DATAPANEL_HASACCOUNT=*; ENERGA_DATAPANEL_BROWSERNOTSUPPORT=*; ENERGA_DATAPANEL_HASACCOUNT=*; TS01d142ed=*; ENERGA_DATAPANEL_AUTOLP=*; JSESSIONID=*; dpInfoModalDoNotShowAgain=*; TS01b7af0e=*
      # DNT: 1
      # Host: mojlicznik.energa-operator.pl
      # Referer: https://mojlicznik.energa-operator.pl/dp/EnergyIndex.do
      # Sec-Fetch-Dest: empty
      # Sec-Fetch-Mode: cors
      # Sec-Fetch-Site: same-origin
      # Sec-GPC: 1
      # User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/103.0.5060.114 Safari/537.36
      # X-Requested-With: XMLHttpRequest

    Args:
      day (str): Day to read data for
      is_producer (bool): Should we get energy produced or consumed

    Returns:
      list: of dict (ts, zone_1, zone_2, zone_3, tariff_avg, estimated, producer)
    """
    from app.config import CONFIG

    mo_sign = '-' if is_producer else '+' #'%2B'

    api_params = {
        'mainChartDate': self._day_to_timestamp(day), # Wednesday, July 12, 2022 12:00:00 AM GMT+02:00 DST => 1657576800000
        'type': 'DAY',
        'meterPoint': self._meter_point_id,
        'mo': f'A{mo_sign}'
    }
    logging.debug("Getting data from Energa at URL: %s with params %s", ENERGA_HISTORICAL_DATA_URL, api_params)

    results = []
    try:
      request = mechanize.Request(url=ENERGA_HISTORICAL_DATA_URL, method='GET', data=api_params)
      json_response = self._scraper.load(url=request, parse_html=False)

      if json_response:
        try:
          measures = json.loads(json_response).get('response', {}).get('mainChart', [])
          results = [
                  {
                    'ts': datetime.fromtimestamp(int(d['tm']) / 1e3, tz=UTC).replace(tzinfo=None),
                    'zone_1': d['zones'][0],
                    'zone_2': d['zones'][1],
                    'zone_3': d['zones'][2],
                    'tariff_avg': d['tarAvg'],
                    'estimated': d['est'],
                    'producer': is_producer
                  } for d in measures
                ]
          if CONFIG.DEBUG:
            # Counts and shapes, not values. The readings are the customer's consumption
            # -- meter readings for a real household -- and they went to stdout on every
            # scrape in the default configuration, because DEBUG defaults to true. A log
            # line is read by whoever has log access; stdout in a container is read by
            # whoever can run `docker logs`.
            logging.debug('energa: %s measures read for meter point %s: keys %s',
                          len(results), self._meter_point_id,
                          sorted(results[0].keys()) if results else [])
        except TypeError as e:
          logging.error(json_response)
          raise e
    except (HTTPError, urllib.error.URLError) as error:
      logging.error('Got an error response from the energa website %s (id: %s): %s',
                    ENERGA_HISTORICAL_DATA_URL, self._meter_point_id, error)

    return results


  # ---- private parts -----

  def _auth(self) -> bool:
    """Login to the Energa website."""
    self._scraper.clear_cookies()
    login_page = self._scraper.load(ENERGA_API_LOGIN_URL)
    token = WebScraper.get_xrf_token(login_page)
    login_response = self._scraper.submit_form(url=ENERGA_API_LOGIN_URL, data={
        'selectedForm': 1,
        'save': 'save',
        '_antixsrf': token,
        'clientOS': 'web',
        'j_username': self._login,
        'j_password': self._password,
        'rememberMe': 'on',
        'loginNow': 'zaloguj się'
    })

    is_login_successful = (
        login_response is not None and
        not WebScraper.is_captcha_shown(login_response) and
        WebScraper.is_logged_in(login_response) and
        self._read_meter_point(login_response) is not None
    )

    if not is_login_successful:
      logging.error('Failed to login to Energa website with user %s; meter point ID read as %s', self._login, self._meter_point_id)
    return is_login_successful

  def _read_meter_point(self, html):
    """Checks whether we are logged in and we know our meter point ID
    """
    meter_point_element = html.select_one('#meterSelectF > option:first-child')
    if meter_point_element:
      self._meter_point_id = meter_point_element.get("value", None)

    logging.debug("METER POINT: %s", self._meter_point_id)
    return self._meter_point_id


  def _day_to_timestamp(self, day):
    """Converts given day as String to a correct timestamp

    Args:
        day (str|date|datetime): day as String following DATE_FORMAT pattern

    Returns:
        int: timestamp in ms for given day
    """
    from app.config import CONFIG

    if isinstance(day, str):
      dt = datetime.strptime(day, CONFIG.DATE_FORMAT)
    elif isinstance(day, date):
      dt = datetime.combine(day, datetime.min.time())
    elif isinstance(day, datetime):
      dt = day
    else:
      return 0

    return int(1000 * dt.replace(tzinfo=ZoneInfo(CONFIG.DATE_TIMEZONE)).timestamp())
