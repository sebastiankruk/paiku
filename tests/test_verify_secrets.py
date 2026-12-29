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
"""Tests for `flask data verify_secrets` against real PostgreSQL."""
from app.models import DB
from app.models.service import EnergaModel, SolaredgeModel


def _seed_credentials(flask_app, tenant_user, other_tenant_user):
  sentinels = [
    'energa-login-secret-1',
    'energa-pass-sentinel-1',
    'se-client-secret-sentinel-1',
    'se-refresh-sentinel-1',
    'se-access-sentinel-1',
    'energa-login-secret-2',
    'energa-pass-sentinel-2',
    'se-v1-key-sentinel-2',
  ]
  with flask_app.app_context():
    e1 = EnergaModel(tenant_id=tenant_user['tenant_id'], login=sentinels[0], _password='')
    e1.password = sentinels[1]
    s1 = SolaredgeModel(tenant_id=tenant_user['tenant_id'], auth_mode='oauth', site_id=101)
    s1.client_secret = sentinels[2]
    s1.refresh_token = sentinels[3]
    s1.access_token = sentinels[4]

    e2 = EnergaModel(tenant_id=other_tenant_user['tenant_id'], login=sentinels[5], _password='')
    e2.password = sentinels[6]
    s2 = SolaredgeModel(tenant_id=other_tenant_user['tenant_id'], auth_mode='v1_legacy', site_id=202)
    s2.api_key = sentinels[7]

    DB.session.add_all([e1, s1, e2, s2])
    DB.session.commit()
  return sentinels


def test_verify_secrets_ok_and_legacy_without_leaking_values(flask_app, tenant_user, other_tenant_user, caplog):
  sentinels = _seed_credentials(flask_app, tenant_user, other_tenant_user)
  runner = flask_app.test_cli_runner()

  result = runner.invoke(args=['data', 'verify_secrets'])

  assert result.exit_code == 0, result.output
  assert f"tenant_id={tenant_user['tenant_id']} energa=OK solaredge=OK(oauth)" in result.output
  assert f"tenant_id={other_tenant_user['tenant_id']} energa=OK solaredge=LEGACY(v1_legacy)" in result.output
  assert 'decrypt_fail=0' in result.output
  assert 'solaredge_legacy=1' in result.output
  for secret in sentinels:
    assert secret not in result.output
    assert secret not in caplog.text
  assert tenant_user['tenant_uuid'] not in result.output
  assert other_tenant_user['tenant_uuid'] not in result.output


def test_verify_secrets_detects_wrong_salt_and_redacts_output(flask_app, tenant_user, other_tenant_user, caplog):
  sentinels = _seed_credentials(flask_app, tenant_user, other_tenant_user)
  original_salt = flask_app.config['SECURITY_PASSWORD_SALT']
  runner = flask_app.test_cli_runner()

  try:
    flask_app.config['SECURITY_PASSWORD_SALT'] = b'wrong-salt-for-test-only'
    result = runner.invoke(args=['data', 'verify_secrets'])
  finally:
    flask_app.config['SECURITY_PASSWORD_SALT'] = original_salt

  assert result.exit_code == 1
  assert f"tenant_id={tenant_user['tenant_id']} energa=FAIL(password)" in result.output
  assert 'FAIL(oauth:client_secret,refresh_token,access_token)' in result.output
  assert f"tenant_id={other_tenant_user['tenant_id']} energa=FAIL(password) solaredge=LEGACY(v1_legacy)" in result.output
  assert 'decrypt_fail=3' in result.output
  for secret in sentinels:
    assert secret not in result.output
    assert secret not in caplog.text


def test_verify_secrets_single_tenant_and_api_key_mode(flask_app, tenant_user):
  api_key_sentinel = 'se-fleet-api-key-sentinel-9'
  with flask_app.app_context():
    e1 = EnergaModel(tenant_id=tenant_user['tenant_id'], login='u', _password='')
    e1.password = 'pw-sentinel-9'
    s1 = SolaredgeModel(tenant_id=tenant_user['tenant_id'], auth_mode='api_key', site_id=303)
    s1.api_key = api_key_sentinel
    DB.session.add_all([e1, s1])
    DB.session.commit()

  runner = flask_app.test_cli_runner()
  result = runner.invoke(args=['data', 'verify_secrets', '--tenant-id', str(tenant_user['tenant_id'])])

  assert result.exit_code == 0, result.output
  assert f"tenant_id={tenant_user['tenant_id']} energa=OK solaredge=OK(api_key)" in result.output
  assert 'Summary: checked=1 decrypt_ok=2 decrypt_fail=0 solaredge_legacy=0' in result.output
  assert api_key_sentinel not in result.output
  assert 'pw-sentinel-9' not in result.output
