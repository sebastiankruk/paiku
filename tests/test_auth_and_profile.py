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
"""Authentication, registration, demo login, and PUBLIC_URL email link tests."""
from unittest.mock import patch

from app.models import DB
from app.models.tenant import UserModel
from tests.conftest import csrf_token_for


def test_login_and_logout_roundtrip(flask_app, client, tenant_user):
  token = csrf_token_for(client, flask_app, '/profile/login')
  resp = client.post(
    '/profile/login',
    data={'csrf_token': token, 'login': tenant_user['login'], 'password': tenant_user['password']},
    follow_redirects=False,
  )
  assert resp.status_code in (301, 302)
  assert '/dashboard' in resp.headers['Location']

  dash = client.get('/dashboard')
  assert dash.status_code == 200

  out = client.get('/profile/logout', follow_redirects=False)
  assert out.status_code in (301, 302)
  assert client.get('/dashboard', follow_redirects=False).status_code in (301, 302)


def test_demo_user_password_bypass_removed(flask_app, make_tenant_user):
  demo = make_tenant_user(email='demo-check@example.com', login='demo_check', password='RealPassword123!', is_demo=True)
  with flask_app.app_context():
    user = DB.session.get(UserModel, demo['user_id'])
    assert user.check_password('RealPassword123!') is True
    assert user.check_password('wrong-password') is False


def test_confirmation_and_reset_emails_use_public_url_not_host_header(flask_app, tenant_user):
  sent = []

  def fake_send(to, subject, html):
    sent.append((to, subject, html))

  with patch('app.email.send_email', side_effect=fake_send):
    with flask_app.test_request_context('/', headers={'Host': 'evil.attacker.example'}):
      user = DB.session.get(UserModel, tenant_user['user_id'])
      user.send_confirmation_email()
      user.init_password_reset()

  assert len(sent) == 2
  for _to, _subject, html in sent:
    assert 'https://paiku.test/' in html
    assert 'evil.attacker.example' not in html
