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
"""Supervised background ingest worker with clean SIGTERM/SIGINT shutdown."""
import logging
import os
import signal
import sys
import threading

_STOP_EVENT = threading.Event()


def _handle_signal(signum: int, _frame) -> None:
  logging.getLogger(__name__).info('Worker received signal %s; shutting down cleanly.', signum)
  _STOP_EVENT.set()


def run_worker(poll_interval_seconds: int = 300) -> int:
  """Run the scheduled sync loop until signaled to stop."""
  from app import create_app
  from app.sync import PVStatsSync

  signal.signal(signal.SIGTERM, _handle_signal)
  signal.signal(signal.SIGINT, _handle_signal)

  app, _mail = create_app()
  log = logging.getLogger(__name__)
  log.info('Paiku ingest worker started (poll_interval=%ss).', poll_interval_seconds)

  while not _STOP_EVENT.is_set():
    try:
      with app.app_context():
        PVStatsSync.schedule_syncs()
        PVStatsSync.run_sync()
    except Exception:  # pylint: disable=broad-except
      log.exception('Worker sync cycle failed; will retry on next poll.')
    _STOP_EVENT.wait(timeout=poll_interval_seconds)

  log.info('Paiku ingest worker exited cleanly.')
  return 0


if __name__ == '__main__':
  interval = int(os.environ.get('PAIKU_WORKER_POLL_SECONDS', '300'))
  sys.exit(run_worker(poll_interval_seconds=interval))
