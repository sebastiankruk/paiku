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
# Wait until PostgreSQL accepts connections using PAIKU_DB_URL.
set -euo pipefail

DB_URL="${PAIKU_DB_URL:-}"
export DB_WAIT_TIMEOUT="${DB_WAIT_TIMEOUT:-60}"

if [ -z "${DB_URL}" ]; then
  echo "wait-for-postgres: PAIKU_DB_URL is not set." >&2
  exit 1
fi

python - <<'PYEOF'
import os, sys, time, psycopg
url = os.environ["PAIKU_DB_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
deadline = time.time() + int(os.environ.get("DB_WAIT_TIMEOUT", "60"))
while True:
  try:
    with psycopg.connect(url, connect_timeout=3) as conn:
      with conn.cursor() as cur:
        cur.execute("SELECT 1")
    sys.exit(0)
  except Exception as exc:
    if time.time() >= deadline:
      print(f"wait-for-postgres: timed out waiting for PostgreSQL: {exc}", file=sys.stderr)
      sys.exit(1)
    time.sleep(1)
PYEOF
