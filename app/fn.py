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
from functools import wraps

# from exceptiongroup import catch

def render(template: str, **kwargs) -> str:
  """Render an HTML template with zero database queries.

  ``is_demo`` is read strictly from the request context (``flask.g``) or authenticated
  session cookie populated at login — never by issuing a SQL query per page render.
  """
  from flask import g, has_request_context, render_template, session

  from revision import revision
  from version import VERSION

  is_demo = False
  if has_request_context():
    if hasattr(g, 'is_demo_tenant'):
      is_demo = bool(g.is_demo_tenant)
    else:
      is_demo = bool(session.get('is_demo_tenant', False))
      g.is_demo_tenant = is_demo

  rev = revision()

  return render_template(
      template,
      vb=f'{VERSION}-{rev}',
      paiku_version=VERSION,
      paiku_revision=rev,
      demo_tag='demo' if is_demo else '',
      **kwargs,
  )


def generate_confirmation_token(email:str) -> str:
    """Helper function to generate confirmation token for the given email

    Args:
        email (str): email for which to generate the token

    Returns:
        str: the token generated
    """
    from flask import current_app
    from itsdangerous import URLSafeTimedSerializer

    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt=current_app.config['SECURITY_PASSWORD_SALT'])


def confirm_token(token:str, expiration:int=3600) -> str | None:
    """Checks the given token by decrypting it to a corresponding email

    Args:
        token (str): token to be checked
        expiration (int, optional): expiration time for the token to check. Defaults to 3600.

    Returns:
        str or None: email corresponding to the given token
    """
    from flask import current_app
    from itsdangerous import URLSafeTimedSerializer

    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = serializer.loads(
            token,
            salt=current_app.config['SECURITY_PASSWORD_SALT'],
            max_age=expiration
        )
    except Exception as e:  # pylint: disable=broad-except
        import logging
        logging.warning('Problem loading secret key: %s', e)
        return None
    return email


def generate_reset_token(user) -> str:
    """Generates random token and assigns it to given user

    Args:
        user (UserModel): User for who to assign the token for

    Returns:
        str: 32 characters string token
    """
    import secrets

    from app.models import DB
    from app.models.tenant import PasswordResetTokenModel

    token = secrets.token_hex(16)

    password_token = PasswordResetTokenModel(user_id = user.id, token = token)
    DB.session.add(password_token)
    DB.session.commit()

    return token


def synchronous( tlockname ):
    """A decorator to place an instance based lock around a method """

    def _synched(func):
        @wraps(func)
        def _synchronizer(self,*args, **kwargs):
            tlock = getattr(self, tlockname, None)
            if tlock is None:
                tlock = getattr(self, tlockname)
            tlock.acquire()
            try:
                return func(self, *args, **kwargs)
            finally:
                tlock.release()
        return _synchronizer
    return _synched


def print_kWh(value: float | None) -> str:
    """Renders given value as kWh or MWh."""
    if value is None:
        return '-'
    from si_prefix import si_format
    svalue = si_format(1000 * float(value), precision=2)
    return f'{svalue}Wh'


def print_currency(value: object, currency: str | None = None, locale: str | None = None) -> str:
    """Format an exact monetary value using the configured currency and locale.

    Never renders scientific notation and always preserves the negative sign.
    """
    if value is None or value == '':
        return '-'
    from decimal import Decimal, InvalidOperation

    from babel.numbers import format_currency
    from flask import current_app, has_app_context

    if has_app_context():
        currency = currency or str(current_app.config.get('SAVINGS_CURRENCY', 'PLN'))
        locale = locale or str(current_app.config.get('SAVINGS_LOCALE', 'pl_PL'))
    else:
        currency = currency or 'PLN'
        locale = locale or 'pl_PL'

    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return '-'
    if not dec.is_finite():
        return '-'
    return format_currency(dec.quantize(Decimal('0.01')), currency, locale=locale)


def granularity_for_range(f_range_begin: str, f_range_end: str) -> str:
    """Return adaptive chart bucket granularity matching ``pv.f_date_trunc``.

    - ``<= 7`` days -> ``'hour'``
    - ``<= 90`` days -> ``'day'``
    - ``<= 730`` days -> ``'week'``
    - ``> 730`` days -> ``'month'``
    """
    from datetime import datetime

    if not f_range_begin or not f_range_end:
        return 'day'

    parsed_begin = None
    parsed_end = None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        if parsed_begin is None:
            try:
                parsed_begin = datetime.strptime(f_range_begin.strip(), fmt)
            except ValueError:
                pass
        if parsed_end is None:
            try:
                parsed_end = datetime.strptime(f_range_end.strip(), fmt)
            except ValueError:
                pass
    if parsed_begin is None or parsed_end is None:
        return 'day'

    days = (parsed_end - parsed_begin).total_seconds() / 86400.0
    if days <= 7:
        return 'hour'
    if days <= 90:
        return 'day'
    if days <= 730:
        return 'week'
    return 'month'


def timestamp_template(f_range_begin: str, f_range_end: str) -> str:
    """Return ApexCharts tooltip date format for the selected timerange."""
    bucket = granularity_for_range(f_range_begin, f_range_end)
    if bucket == 'hour':
        return 'yyyy-MM-dd HH:mm'
    if bucket == 'month':
        return 'yyyy-MM'
    return 'yyyy-MM-dd'

def apexcharts_options(chart_options:dict)->str:
    """Generates dictionary in javascript for ApexOptions
    """
    import json

    def _deep_update(d_orig:dict, d_update:dict)->dict:
        for key, value in d_update.items():
            if value is None:
                del d_orig[key]
            elif isinstance(value, dict) and key in d_orig and isinstance(d_orig[key], dict):
                _deep_update(d_orig[key], value)
            else:
                d_orig[key] = value

        return d_orig

    default_options = {
        "chart": {
            "height": 350,
            "type": 'area',
        },
        "dataLabels": {
            "enabled": False
        },
        "xaxis": {
            "type": 'datetime',
            "tickAmount": 2,
            "labels": {
                "format": 'yyyy-MM-dd',
            }
        },
        "tooltip": {
            "x": {
                "format": 'yyyy-MM-dd HH:mm'
            }
        },
        "labels": {
            "datetimeFormatter": {
                "year": 'yyyy',
                "month": 'MM',
                "day": 'yyy-dd-MM',
                "hour": 'HH:mm'
            }
        },
        "fill": {
            "type": 'gradient',
            "gradient": {
                "opacityFrom": 0.6,
                "opacityTo": 0.8,
            }
        },
        "legend": {
            "position": 'top',
            "horizontalAlign": 'left'
        },
        "stroke": {
            "width": 1,
            "curve": 'smooth',
        },
        "series": [],
        "title": {
            "text": 'Chart title',
        },
        "noData": {
            "text": 'Ładowanie danych...'
        }
    }

    return json.dumps(_deep_update(default_options, chart_options))
