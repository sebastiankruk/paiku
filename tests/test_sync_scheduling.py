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
"""Real PostgreSQL 18 tests for sync scheduling backoff, daily failure cap, and call pacing."""
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import event, text

from app.models import DB
from app.models.service import EnergaModel as EnergaCredsModel
from app.models.service import SolaredgeModel as SolaredgeCredsModel
from app.models.task import SyncModel
from app.sync import PVStatsSync


def _attach_solaredge(tenant_id: int, site_id: int = 12345) -> SolaredgeCredsModel:
  row = SolaredgeCredsModel(tenant_id=tenant_id, site_id=site_id, auth_mode='fleet')
  row.api_key = 'synthetic-fleet-key'
  DB.session.add(row)
  DB.session.commit()
  return row


def _attach_energa(tenant_id: int) -> EnergaCredsModel:
  row = EnergaCredsModel(tenant_id=tenant_id, login='synthetic_user')
  row.password = 'synthetic-pass'
  DB.session.add(row)
  DB.session.commit()
  return row


@contextmanager
def _midday_pg_timezone(session):
  """Pin every transaction to a TimeZone where local time is ~12:xx so tests never flake near midnight."""
  from app.models import DB

  utc_hour = session.execute(text("SELECT EXTRACT(HOUR FROM NOW() AT TIME ZONE 'UTC')::int")).scalar()
  session.commit()
  offset = 12 - int(utc_hour)
  if offset > 12:
    offset -= 24
  if offset < -11:
    offset += 24
  tz_stmt = text(f"SET LOCAL TIME ZONE '{offset}'")

  def _apply_tz(conn):
    conn.execute(tz_stmt)

  event.listen(DB.engine, 'begin', _apply_tz)
  try:
    local_hour = session.execute(text('SELECT EXTRACT(HOUR FROM CURRENT_TIMESTAMP)::int')).scalar()
    assert local_hour == 12
    yield
  finally:
    event.remove(DB.engine, 'begin', _apply_tz)
    session.rollback()


def _insert_sync(tenant_id: int, *, finished_minutes_ago: int | None, errors: str | None) -> SyncModel:
  if finished_minutes_ago is None:
    row = DB.session.execute(
      text(
        'INSERT INTO task.sync (tenant_id, initialize, start_at, finished_at, errors) '
        'VALUES (:tid, FALSE, LOCALTIMESTAMP, NULL, :err) RETURNING id'
      ),
      {'tid': tenant_id, 'err': errors},
    ).scalar()
  else:
    row = DB.session.execute(
      text(
        'INSERT INTO task.sync (tenant_id, initialize, start_at, finished_at, errors) '
        "VALUES (:tid, FALSE, LOCALTIMESTAMP - (:mins || ' minutes')::interval, "
        "LOCALTIMESTAMP - (:mins || ' minutes')::interval, :err) RETURNING id"
      ),
      {'tid': tenant_id, 'mins': finished_minutes_ago + 1, 'err': errors},
    ).scalar()
    DB.session.execute(
      text("UPDATE task.sync SET finished_at = LOCALTIMESTAMP - (:mins || ' minutes')::interval WHERE id = :id"),
      {'mins': finished_minutes_ago, 'id': row},
    )
  DB.session.commit()
  return DB.session.get(SyncModel, row)


def test_schedule_skips_recent_failure_within_cooldown(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      _insert_sync(tid, finished_minutes_ago=30, errors='SolarEdge:-1')

      added = PVStatsSync.schedule_syncs()
      assert added == 0
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 0


def test_schedule_retries_after_cooldown_when_under_daily_cap(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      _insert_sync(tid, finished_minutes_ago=180, errors='SolarEdge:-1')
      _insert_sync(tid, finished_minutes_ago=120, errors='SolarEdge:-1')
      _insert_sync(tid, finished_minutes_ago=61, errors='SolarEdge:-1')

      added = PVStatsSync.schedule_syncs()
      assert added == 1
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 1


def test_schedule_stops_after_four_failures_today_and_resets_next_day(flask_app, tenant_user, make_tenant_user):
  tid = tenant_user['tenant_id']
  yesterday_user = make_tenant_user(email='yest@example.com', login='yest_user')
  yid = yesterday_user['tenant_id']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      for mins in (240, 180, 120, 65):
        _insert_sync(tid, finished_minutes_ago=mins, errors='SolarEdge:-1')

      _attach_solaredge(yid)
      for mins in (24 * 60 + 240, 24 * 60 + 180, 24 * 60 + 120, 24 * 60 + 65):
        _insert_sync(yid, finished_minutes_ago=mins, errors='SolarEdge:-1')

      added = PVStatsSync.schedule_syncs()
      assert added == 1
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 0
      assert SyncModel.query.filter_by(tenant_id=yid, finished_at=None).count() == 1


def test_manual_schedule_bypasses_cooldown_and_cap_but_not_running_sync(flask_app, tenant_user):
  tid = tenant_user['tenant_id']
  tuuid = tenant_user['tenant_uuid']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      for mins in (240, 180, 120, 10):
        _insert_sync(tid, finished_minutes_ago=mins, errors='SolarEdge:-1')

      assert PVStatsSync.schedule_syncs() == 0
      assert PVStatsSync.schedule_syncs(tenant_uuid=tuuid) == 1
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 1
      # Second manual trigger while pending/running must not duplicate
      assert PVStatsSync.schedule_syncs(tenant_uuid=tuuid) == 0


def test_success_today_suppresses_and_failure_does_not_block_demo(flask_app, tenant_user, make_tenant_user):
  tid = tenant_user['tenant_id']
  demo_user = make_tenant_user(email='demo@example.com', login='demo_sched', is_demo=True)
  did = demo_user['tenant_id']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      _insert_sync(tid, finished_minutes_ago=120, errors=None)
      assert PVStatsSync.schedule_syncs() == 1  # only demo scheduled
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 0
      assert SyncModel.query.filter_by(tenant_id=did, finished_at=None).count() == 1


def test_failure_does_not_pollute_last_good_sync_for_demo(flask_app, tenant_user, make_tenant_user):
  tid = tenant_user['tenant_id']
  demo_user = make_tenant_user(email='demo2@example.com', login='demo_sched2', is_demo=True)
  did = demo_user['tenant_id']
  with flask_app.app_context():
    with _midday_pg_timezone(DB.session):
      _attach_solaredge(tid)
      # Demo succeeded 30 minutes ago; real tenant failed 10 minutes ago.
      _insert_sync(did, finished_minutes_ago=30, errors=None)
      _insert_sync(tid, finished_minutes_ago=10, errors='SolarEdge:-1')
      # Demo should be rescheduled (last good non-demo sync is NULL), real tenant skipped by cooldown.
      assert PVStatsSync.schedule_syncs() == 1
      assert SyncModel.query.filter_by(tenant_id=did, finished_at=None).count() == 1
      assert SyncModel.query.filter_by(tenant_id=tid, finished_at=None).count() == 0


def test_sync_passes_timezone_and_paces_actual_calls(flask_app, tenant_user, monkeypatch):
  from zoneinfo import ZoneInfo

  import app.db as app_db
  from app.config import CONFIG

  tid = tenant_user['tenant_id']
  tuuid = tenant_user['tenant_uuid']

  class FakeResp:
    status_code = 200
    headers = {}

    def __init__(self, body):
      self._body = body

    def json(self):
      return self._body

  class FakeSession:
    def __init__(self, token_expired=False):
      self.calls = []
      self.token_expired = token_expired

    def get(self, url, **kw):
      self.calls.append(('get', url, kw))
      return FakeResp({'unit': 'Wh', 'resolution': 'QUARTER_HOUR', 'values': []})

    def post(self, url, **kw):
      self.calls.append(('post', url, kw))
      return FakeResp({'access_token': 'new-at', 'refresh_token': 'new-rt', 'expires_in': 3600})

  with flask_app.app_context():
    _attach_energa(tid)
    se_row = _attach_solaredge(tid, site_id=77)
    se_row.auth_mode = 'oauth'
    se_row.refresh_token = 'init-rt'
    se_row.access_token = 'init-at'
    se_row.token_expires_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)
    DB.session.commit()

    monkeypatch.setattr(CONFIG, 'SOLAREDGE_MAX_CALLS_PER_SYNC', 5)
    monkeypatch.setattr(CONFIG, 'DATE_TIMEZONE', 'Europe/Warsaw')
    monkeypatch.setattr(CONFIG, 'SOLAREDGE_CLIENT_ID', 'svc-cid')
    monkeypatch.setattr(CONFIG, 'SOLAREDGE_CLIENT_SECRET', 'svc-sec')
    monkeypatch.setattr('app.ingest.energa.EnergaAPI', lambda **_kw: SimpleNamespace(is_ready=lambda: False))
    monkeypatch.setattr(app_db, 'get_last_full_day', lambda _tid: None)
    monkeypatch.setattr(app_db, 'list_full_days', lambda *_a, **_kw: [])
    monkeypatch.setattr(app_db, 'add_data', lambda **_kw: None)
    monkeypatch.setattr(app_db, 'check_sync_status', lambda **_kw: (tid, False, False, False, None))
    monkeypatch.setattr(app_db, 'sync_calculations', lambda *_a, **_kw: None)

    syncer = PVStatsSync(tenant_uuid=tuuid)
    assert syncer.solaredge_api is not None
    assert syncer.solaredge_api.timezone == ZoneInfo('Europe/Warsaw')

    # Case 1: 5 missing days * 2 calls/day = 10 calls; cap=5 allows 2 days (4 calls), stops before day 3 (6 > 5)
    sess1 = FakeSession()
    syncer.solaredge_api.session = sess1
    syncer.solaredge_api.calls_made = 0
    syncer.energa_api = SimpleNamespace(is_ready=lambda: False)
    _start, actual_end, err = syncer.sync(start_date='2026-11-01', end_date='2026-11-05')
    assert err is None
    assert len(sess1.calls) == 4
    assert actual_end == date(2026, 11, 2)

    # Case 2: expired token refresh on day 1 = 1 POST + 2 GET = 3 calls; day 2 = 2 GET (total 5 <= 5); stops before day 3
    syncer.solaredge_credentials.token_expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=10)
    syncer.solaredge_credentials.calls_today = 0
    DB.session.commit()
    sess2 = FakeSession()
    syncer.solaredge_api.session = sess2
    syncer.solaredge_api.calls_made = 0
    _start2, actual_end2, err2 = syncer.sync(start_date='2026-11-01', end_date='2026-11-05')
    assert err2 is None
    assert len(sess2.calls) == 5
    assert sess2.calls[0][0] == 'post'
    assert actual_end2 == date(2026, 11, 2)
