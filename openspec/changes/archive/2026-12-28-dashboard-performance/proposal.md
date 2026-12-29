## Why

`/dashboard` and `/dashboard/storage` are unusably slow over multi-year ranges, and the cause is
structural rather than a missing index. Three mechanisms compound:

**The sync-check function runs on every page load.** `app/db.py:86-100` calls `pv.f_check_sync`, a
187-line function with nine CTEs. It scans `pv.energa` twice and `pv.energa_storage` twice, evaluates
`LAG(period_end) OVER (ORDER BY period_start)` four times over `costs.energa_bills`, performs a
26,000 × 26,000 hash join between `pv.energa` and `pv.energa_storage`, and performs a range join from
`costs.energa_bills` across the whole of `pv.energa_storage`. It is called from `app/dashboard.py:37`,
`app/dashboard.py:215`, `app/costs.py:36` and `app/costs.py:37` — every dashboard and every bill page —
and its entire result is used for two booleans that render a warning icon.

**Nothing is indexed on `tenant_id`.** Across all 21 migrations and every model there is no
`CREATE INDEX` and no `index=True`; the only indexes are the implicit primary keys. `pv.energa`'s
primary key is `(ts, producer, tenant_id)`, so `tenant_id` is the *third* column and no index can
serve a `WHERE tenant_id = :t` predicate. Every tenant-filtered query in the database is a sequential
scan of the whole table across all tenants. This is also why `f_check_sync` gets slower with every new
tenant.

**The range predicate cannot use any index at all.** `pv.f_in_range` compares
`ts::date >= range_begin` — casting the *column* — so the planner has no sargable predicate on `ts`.
`pv.f_get_tenant_stats`, which every dashboard page calls, therefore scans the tenant's entire history
four times per request regardless of the requested range. `pv.f_date_trunc` compounds it: both chart
queries put it in `GROUP BY 1` (`app/resources/sql/pv/produced_consumed.sql:2-4`,
`app/resources/sql/pv/in_storage.sql:2-4`) and it re-parses its two range arguments from `VARCHAR`
once per row. A one-year range costs the same as a five-year range, because the range is never used to
narrow anything.

There are also correctness defects found while tracing this, which have to be fixed before any
optimisation can be trusted: `public.f_first`/`f_last` are order-dependent aggregates declared
`PARALLEL SAFE`; the `tenant.power` validity predicate in
`app/resources/sql/costs/energa_bills_estimate.sql:22-24` and
`setup/db/functions/pv/f_energa_storage.ddl.sql:112-113` is inverted, so it matches only rows that
straddle the hour and the bill estimate silently under-counts;
`pv.f_get_energy_age` hardcodes tenant id `2`; `pv.f_calculate_energy_age_incremental` is named
"incremental" but still recurses over the whole history with a `LIMIT 1` per step.

## What Changes

- A composite index on `tenant_id` as the **leading** column of every tenant-partitioned table, so a
  tenant's rows are contiguous and every tenant-filtered predicate becomes an index scan.
- Range predicates rewritten so they compare the timestamp column directly against a bound, removing the
  column cast. The granularity is computed once per request in Python and passed as a bound parameter,
  replacing the per-row SQL function that both chart queries group by.
- The two un-materialized completeness views — `pv.v_solaredge_dates`, `pv.v_energa_dates`, each a
  `GROUP BY ts::date HAVING COUNT(*)` over an entire table, evaluated on every storage page render just
  to populate a date picker — become an incrementally maintained daily rollup table.
- The sync-check result is computed on the write path, after a sync completes, and stored. Page reads
  take the stored value. The warning icon still shows, and it shows a value that was correct when it
  was computed rather than one recomputed expensively on every view.
- The expensive ingest functions stop recomputing history: they compute only the rows after the last
  one already stored, so a daily sync costs a day's work rather than three years'.
- `sync_energy_storage_daily`'s thirty-one per-day round-trips become one set-based statement, and its
  `DATE(hour) = f_date` predicate becomes a range comparison.
- The shared `render()` helper stops performing a database query. The demonstration-tenant check moves
  to per-request caching.
- The order-dependent aggregates are declared correctly and made deterministic.
- The inverted validity predicate is corrected in both places it appears, and the hardcoded tenant
  identifier is parameterised.
- Changing the date range refreshes the chart without reloading the page, so the expensive work happens
  once instead of on every range change.
- Dead code found during the trace is deleted: two recursive range functions with no caller, two query
  resources with no caller, an unused reset routine, the development SQL scratch files, and two demo
  query files that call a function that does not exist.
- A performance budget is stated and enforced by a test against a real PostgreSQL instance seeded with
  five years of data across several tenants, measuring both wall-clock time and the number of database
  round-trips per page.

## Capabilities

### New Capabilities

- `dashboard-latency`: the dashboard and storage pages meet a stated wall-clock and round-trip budget
  over a multi-year range against a realistically sized dataset, and the budget is enforced by a test
  that fails when it is exceeded.
- `database-access-efficiency`: tenant-partitioned data is indexed by tenant, range predicates are
  sargable, granularity is computed once per request, incremental work is genuinely incremental, and
  set-based operations replace per-row round-trips.
- `derived-data-correctness`: the aggregates whose results depended on evaluation order, the validity
  predicate that matched nothing, and the hardcoded tenant identifier are corrected, and each
  correction is pinned by a test that fails against the current behaviour.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **New**: a migration adding indexes, a migration creating the daily rollup table, a background
  computation of the sync-check result with a stored read path, a seeded performance fixture, and a
  budget test.
- **Queries**: `app/resources/sql/pv/produced_consumed.sql`, `app/resources/sql/pv/in_storage.sql`,
  `app/resources/sql/costs/energa_bills_estimate.sql`,
  `app/resources/sql/admin/list_tenants_and_stats.sql`.
- **Database functions**: all of `setup/db/functions/pv/**` and `setup/db/functions/public/**`; the
  views under `setup/db/views/pv/**` are replaced by the rollup table.
- **Application**: `app/db.py`, `app/dashboard.py`, `app/costs.py`, `app/fn.py`, `app/sync.py`,
  `app/templates/macros/apexchart.html`, `app/templates/_i/dash.html`, the date-picker script.
- **Cost estimate change**: fixing the validity predicate changes the numbers the bill estimate
  produces. That is the point, and it is called out in the runbook notes for `cost-and-savings-engine`,
  which consumes these figures.
- **Depends on**: `test-suite` for the harness this change's budget test runs in. The performance test
  is written against a real PostgreSQL instance, never SQLite, because SQLite cannot express
  `generate_series`, recursive CTEs or window functions and would pass a broken query.
- **Sequencing note**: `test-suite` should land first, so the budget test lands with a harness rather
  than with an ad-hoc script.
