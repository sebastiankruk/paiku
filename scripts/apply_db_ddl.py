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
"""Deterministically apply Paiku's PostgreSQL schemas, functions, and views in dependency order.

Replaces the non-deterministic `find`-based loader in `setup/init-paiku-db-fv.sh`.
Reusable by `deploy/docker-entrypoint.sh`, `tests/conftest.py`, and CLI tooling.
"""
import argparse
import os
import sys
from pathlib import Path

import psycopg

REPO_ROOT = Path(__file__).resolve().parent.parent
DB_ROOT = REPO_ROOT / 'setup' / 'db'

REQUIRED_SCHEMAS = ('tenant', 'service', 'pv', 'costs', 'task')

# Topological dependency order verified against a clean empty PostgreSQL 18 database.
ORDERED_DDL_FILES = (
  'functions/public/f_first_last.ddl.sql',
  'functions/public/f_month_diff.ddl.sql',
  'views/pv/v_solaredge_dates.ddl.sql',
  'views/pv/v_energa_dates.ddl.sql',
  'functions/pv/f_in_range.ddl.sql',
  'functions/pv/f_valid_range.ddl.sql',
  'functions/pv/f_date_trunc.ddl.sql',
  'functions/pv/f_full_first_day.ddl.sql',
  'functions/pv/f_full_last_day.ddl.sql',
  'functions/pv/f_comparison_ranges.ddl.sql',
  'functions/pv/f_all_ranges_back.ddl.sql',
  'functions/pv/f_energa_combined.ddl.sql',
  'functions/pv/f_energa_storage.ddl.sql',
  'functions/pv/f_sync_energy_storage_daily.ddl.sql',
  'functions/pv/f_energy.ddl.sql',
  'functions/pv/f_get_energy_age.ddl.sql',
  'functions/pv/f_calculate_energy_age_incremental.ddl.sql',
  'functions/pv/f_get_tenant_stats.ddl.sql',
  'functions/pv/f_get_tenant_stats_history.ddl.sql',
  'functions/pv/f_check_update_dates.ddl.sql',
  'functions/pv/f_check_sync.ddl.sql',
  'functions/pv/f_energy_bills_compared.ddl.sql',
  'functions/pv/demo/f_randomize.ddl.sql',
  'functions/pv/demo/f_generate_demo.ddl.sql',
)


def normalize_pg_url(url: str) -> str:
  """Strip SQLAlchemy psycopg driver prefix for direct psycopg3 connections."""
  return url.replace('postgresql+psycopg://', 'postgresql://', 1)


def apply_ddl(db_url: str, db_root: Path = DB_ROOT, include_schemas: bool = True) -> list[str]:
  """Ensure required schemas exist and apply every DDL file in topological order."""
  applied: list[str] = []
  with psycopg.connect(normalize_pg_url(db_url), autocommit=True) as conn:
    with conn.cursor() as cur:
      if include_schemas:
        for schema in REQUIRED_SCHEMAS:
          cur.execute(f'CREATE SCHEMA IF NOT EXISTS {schema}')
      for rel in ORDERED_DDL_FILES:
        path = db_root / rel
        if not path.exists():
          raise FileNotFoundError(f'Missing expected DDL file: {path}')
        sql = path.read_text(encoding='utf-8')
        cur.execute(sql)
        applied.append(rel)
  return applied


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--db-url', default=os.environ.get('PAIKU_DB_URL', ''), help='PostgreSQL connection URL')
  parser.add_argument('--no-schemas', action='store_true', help='Skip CREATE SCHEMA IF NOT EXISTS')
  args = parser.parse_args()

  if not args.db_url:
    print('ERROR: --db-url or PAIKU_DB_URL is required.', file=sys.stderr)
    return 1

  applied = apply_ddl(args.db_url, include_schemas=not args.no_schemas)
  print(f'OK: applied {len(applied)} DDL files in topological order.')
  return 0


if __name__ == '__main__':
  sys.exit(main())
