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
# Container entrypoint:
#   1. Wait for PostgreSQL
#   2. Optionally initialize fresh DB or run Alembic migrations + deterministic DDL sync (PAIKU_RUN_MIGRATIONS=1)
#   3. Exec requested role (gunicorn web server or supervised Python ingest worker)
set -euo pipefail

if [ "${PAIKU_SKIP_DB_WAIT:-0}" != "1" ] && [ -n "${PAIKU_DB_URL:-}" ]; then
  /usr/local/bin/wait-for-postgres.sh
fi

if [ "${PAIKU_RUN_MIGRATIONS:-0}" = "1" ]; then
  echo "entrypoint: ensuring PostgreSQL schemas..."
  IS_FRESH="$(python - <<'PYEOF'
import os, psycopg
url = os.environ["PAIKU_DB_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
with psycopg.connect(url, autocommit=True) as conn:
  with conn.cursor() as cur:
    for schema in ("tenant", "service", "pv", "costs", "task"):
      cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    cur.execute("SELECT to_regclass('public.alembic_version'), to_regclass('tenant.profile')")
    av, tp = cur.fetchone()
    print("yes" if (av is None and tp is None) else "no")
PYEOF
)"
  if [ "${IS_FRESH}" = "yes" ]; then
    echo "entrypoint: fresh database detected — creating baseline schema and applying additive migrations..."
    python -c "from app import create_app; from app.models import DB; app, _ = create_app(init_db=False); ctx = app.app_context(); ctx.push(); DB.create_all()"
    flask db stamp a5e0b7c2d9f1
    flask db upgrade
  else
    echo "entrypoint: running alembic migrations..."
    flask db upgrade
  fi
  echo "entrypoint: applying SQL functions and views in topological order..."
  python scripts/apply_db_ddl.py --no-schemas
fi

exec "$@"
