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

## 1. Correctness fixes first

- [x] 1.1 Correct the inverted `tenant.power` validity predicate in `app/resources/sql/costs/energa_bills_estimate.sql:22-24`, and verify with a unit test that an open-ended row starting before the hour now matches, a row ending before it does not, and a row starting after it does not
- [x] 1.2 Apply the same correction to `setup/db/functions/pv/f_energa_storage.ddl.sql:112-113`, and verify no occurrence of the inverted form remains anywhere in the query and function files
- [x] 1.3 Record in the migration notes and the change log that `sent_to_vstorage` and `active_energy_excise` were understated, why, and that they now move upward
- [x] 1.4 Reimplement `public.f_first`/`public.f_last` in `setup/db/functions/public/f_first_last.ddl.sql` to be order-independent by a stated ordering, drop the unsupported parallel-safety declaration until it is true, and verify the result is identical with rows supplied in different physical orders
- [x] 1.5 Replace the per-bucket `f_last(es.in_storage)` in `app/resources/sql/pv/in_storage.sql:5` and the `acc_consumed`/`acc_produced` uses in `costs/energa_bills_estimate.sql:2-3` with the order-independent form, and verify a bucket whose first and last rows differ reports the last row's value
- [x] 1.6 Parameterise the hardcoded tenant identifier at `setup/db/functions/pv/f_get_energy_age.ddl.sql:52`, and verify the function returns each tenant's own value when called for several tenants
- [x] 1.7 Add `scripts/check_sql_literals.py` failing on a literal identifier in a database function body, and verify it fails on a planted literal

## 2. Regression harness for incremental computation

- [x] 2.1 Write a seeded fixture generator producing deterministic multi-tenant data with an interrupted and resumed history, fixed-seed so results are reproducible, generated into the test volume rather than committed, and verify two runs produce identical data
- [x] 2.2 Write a test that runs each derived computation both incrementally and as a full recomputation over the same seeded range for every tenant, and requires equality of every derived value
- [x] 2.3 Verify the comparison test passes against the current full-recomputation code, establishing it as a usable gate
- [x] 2.4 Deliberately shift an incremental boundary by one row and verify the comparison test fails and names the differing value, so the test is known to catch this class of defect

## 3. Indexes

- [x] 3.1 Add `CREATE INDEX CONCURRENTLY` on `(tenant_id, ts)` for `pv.energa` and `pv.solaredge`, on `(tenant_id, hour)` for `pv.energy` and `pv.energa_storage`, on `(tenant_id, selected_date)` for `pv.energy_age`, on `(tenant_id, valid_from)` for `costs.energa_tariff` and `(tenant_id, period_start)` for `costs.energa_bills`, outside a transaction, and verify each succeeds
- [x] 3.2 Add the paired Alembic revisions recording the concurrent index step so an installation's
      migration state matches its schema, and verify a fresh database at migration head has every index
- [x] 3.3 Write `scripts/check_indexes.py` reflecting the models and failing on any tenant-partitioned
      table without a tenant-leading index, and verify it fails before the indexes are added and passes
      after
- [x] 3.4 Verify with the planner's own output that a tenant-filtered range query on each indexed table
      is an index scan, and record the before and after plans
- [x] 3.5 Verify a tenant with little data renders faster than one with five years, confirming the
      query no longer reads across tenants

## 4. Sargable predicates and Python-side granularity

- [x] 4.1 Rewrite `pv.f_in_range` in `setup/db/functions/pv/f_in_range.ddl.sql` to compare the timestamp
      column directly against timestamp bounds using a half-open range, and verify a range whose end
      falls mid-day still includes the whole end date, preserving the previous semantics
- [x] 4.2 Add a check that inspects the predicates of every query resource and function for a
      transformation applied to a filtered timestamp column, and verify it fails on the current code and
      passes after the change
- [x] 4.3 Implement the granularity rule as a small pure function in `app/charts.py` — at most seven days
      is hourly, more than 365 days is weekly, otherwise daily — and verify with a unit test covering
      each threshold and both sides of it
- [x] 4.4 Replace `pv.f_date_trunc` in `app/resources/sql/pv/produced_consumed.sql` and
      `pv/in_storage.sql` with a plain bucket expression taking the granularity as a bound parameter,
      and verify the grouping key contains no expression
- [x] 4.5 Verify the granularity is evaluated once per request and not per row, by comparing the plan
      and the round-trip count before and after
- [x] 4.6 Verify a one-year range is measurably cheaper than a five-year range, and that the ratio is
      consistent with the ratio of the ranges

## 5. Daily rollup replacing the completeness views

- [x] 5.1 Add a migration creating `pv.source_day(tenant_id, day, source, row_count)` with a primary key
      on tenant, day and source, and verify it exists at migration head
- [x] 5.2 Backfill it from the existing data with the ingest quiesced, and verify the row count matches
      the number of distinct days present in the source tables
- [x] 5.3 Maintain it incrementally at the end of each day's ingest, and verify a day's rows update the
      rollup exactly once and re-running is idempotent
- [x] 5.4 Rewrite `pv.f_full_last_day` and `pv.f_full_first_day` as single lookups against the rollup,
      and verify they return dates identical to the current functions for every tenant
- [x] 5.5 Drop `pv.v_energa_dates` and `pv.v_solaredge_dates` with paired migrations, and verify a
      storage page render performs no aggregation over the source tables
- [x] 5.6 Add a check that no remaining function or query references the dropped views, and verify it
      passes

## 6. Sync check moved to the write path

- [x] 6.1 Add a status table storing the sync-check result per tenant with its computation time, and
      verify it is written by the write path and read by the pages
- [x] 6.2 Run the computation at the end of each sync and store the result, and verify the stored
      result equals what the current function returns for the same tenant
- [x] 6.3 Compute once for every existing tenant and verify every tenant has a stored result
- [x] 6.4 Add a declared maximum age; make the indicator show unknown when the result is older, and
      name which of "never computed" and "computed too long ago" applies, and verify both cases
- [x] 6.5 Switch `app/dashboard.py:37`, `app/dashboard.py:215` and `app/costs.py:36-37` to read the
      stored value, and verify no dashboard or bill page request calls the expensive function
- [x] 6.6 Give the user a way to compute the status on demand when it is unknown, and verify invoking it
      produces and stores a result

## 7. Incremental ingest

- [x] 7.1 Give `pv.f_energa_combined` a start bound and aggregate only energa rows at or after it, and
      verify the window-function ranking no longer sorts the tenant's full history
- [x] 7.2 Give `pv.f_energy` a lower bound so its three materialisations and two joins are bounded to the
      hours after the last stored hour, and verify against the full recomputation
- [x] 7.3 Give `pv.f_energa_storage` a lower bound so its recursion starts from stored state rather than
      from the beginning, and verify its recursion step count is bounded by the new rows rather than by
      total history
- [x] 7.4 Rewrite `pv.f_sync_energy_storage_daily` to take a date range with a half-open predicate on the
      hour column, and verify the plan uses the index
- [x] 7.5 Remove the redundant `OFFSET (SELECT COUNT(*) …)` filter from
      `app/resources/sql/sync_energa_storage.sql` now that the bound is inside the function, and verify
      the inserted rows are identical
- [x] 7.6 Verify every step passes the incremental-versus-full regression test, and record the measured
      per-step timing before and after

## 8. Set-based daily sync and per-request caching

- [x] 8.1 Replace the 31-iteration loop in `app/db.py:159-180` with one call taking a date range, and
      verify the round-trip count is 1 rather than 31 and the computed values are equal
- [x] 8.2 Add `scripts/check_roundtrips.py` failing on a per-row query loop in an operation that
      processes per-row data, and verify it fails on the current code
- [x] 8.3 Move the demonstration-tenant check out of `app/fn.py:23` into per-request caching on the
      request-scoped context, and verify no rendered page issues a query from the rendering helper
- [x] 8.4 Verify `app/profile.py:105` no longer creates or modifies a row while rendering the login page
- [x] 8.5 Verify a request rendering several templates obtains the value once

## 9. Chart refresh without page reload

- [x] 9.1 Add a summary endpoint returning only the page's summary figures for a range, and verify it
      returns the same figures a fresh page load shows
- [x] 9.2 Change the date-picker handler in `app/static/script/paiku-datepicker.js` to request the
      chart endpoint and the summary endpoint rather than reloading the page, and verify the chart and
      the summary figures both update
- [x] 9.3 Verify the summary figures after a range change equal those from a freshly loaded page for
      that range
- [x] 9.4 Verify that changing the range several times in one session performs no round-trip belonging
      to the initial page render

## 10. Dead code removal

- [x] 10.1 Confirm and delete `pv.f_all_ranges_back` and `pv.f_get_tenant_stats_history` with paired
      migrations, and verify neither is referenced by any query, model or migration
- [x] 10.2 Delete `app/resources/sql/get_energy_age.sql` and
      `app/resources/sql/needs_action_check.sql` and the unreachable `pv.f_get_energy_age`, with paired
      migrations
- [x] 10.3 Delete `app/db.py:227-236 reset_data_since`, and verify no caller exists
- [x] 10.4 Delete the `src/sql/` scratch files
- [x] 10.5 Delete `app/resources/sql/demo/generate_pv_solaredge.sql` and `generate_pv_energa.sql`, which
      call `pv.f_randomizeAVG`, a function defined nowhere, and verify `pv.f_randomize` remains
- [x] 10.6 Add a check resolving every function named by every query resource against the database
      definitions, and a check failing on a schema object with no reference, and verify both pass
- [x] 10.7 Verify an instance built from the previous migrations, then migrated, has no dropped object
      remaining

## 11. Budget test and verification

- [x] 11.1 Declare the wall-clock and round-trip budgets as values in the repository with a stated
      rationale and the measurement conditions, and verify the budget test evaluates against the
      declared values
- [x] 11.2 Write the budget test for `/dashboard` and `/dashboard/storage` against a real PostgreSQL
      instance seeded with five years of data and several tenants, and verify it runs against
      PostgreSQL rather than a substitute
- [x] 11.3 Verify the budget test fails when a full scan is deliberately reintroduced, so the budget is
      known to be capable of failing
- [x] 11.4 Enable the budget test in continuous integration on a merged pull request and verify it is
      green with the measured time and round-trip counts recorded in the run output
- [x] 11.5 Verify the whole change: the regression test, the index check, the predicate check, the round-trip check, the dead-code checks and the budget test all pass, and the affected figures' change is documented