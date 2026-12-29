## Context

See proposal.md — Why. The mechanism-level evidence, because the design depends on which mechanism is
responsible for which cost:

### 1. `pv.f_check_sync` — the dominant cost, called for two booleans

187 lines, nine CTEs. Per invocation:

| CTE | Lines | Cost |
| --- | --- | --- |
| `cte_energa_prior_april22` | 13-24 | scan of `pv.energa` |
| `cte_energa` | 26-36 | scan of `pv.energa` again |
| `cte_energa_storage_prior_april22` | 38-49 | scan of `pv.energa_storage` |
| `cte_energa_storage` | 51-61 | scan of `pv.energa_storage` again |
| `cte_bills_gaps` | 63-76 | `LAG(period_end) OVER (ORDER BY period_start)` — **evaluated 4×** |
| `cte_bills_prior_april22` | 78-92 | scan of `costs.energa_bills` again |
| `cte_bill_gaps_agg` | 94-102 | re-reads `cte_bills_gaps` |
| `cte_too_old_storage` | 103-114 | `pv.energa` ⋈ `pv.energa_storage` on `(tenant_id, hour=ts)`, with `s.create_ts < e.ingest_ts` — **26k × 26k hash join** |
| `cte_bills_to_update` | 115-128 | `costs.energa_bills` ⟕ `pv.energa_storage` on `s.hour >= b.period_start AND s.hour < b.period_end` — **range join over the whole storage table** |

Callers: `app/dashboard.py:37`, `app/dashboard.py:215`, `app/costs.py:36`, `app/costs.py:37`.
Consumers: `needs_bills`, `bills_incorrect` → `app/dashboard.py:141-142`, `app/costs.py:36-37`. Two
booleans.

### 2. No index leads with `tenant_id`

`migrations/versions/07e343e7c3ce_.py:30` creates `pv.energa` with PK `(ts, producer, tenant_id)`.
Across all 21 migrations and every model: no `CREATE INDEX`, no `index=True`. So:

- `pv.energa` — `tenant_id` is 3rd ⇒ no index serves `WHERE tenant_id = :t`
- `pv.solaredge`, `pv.energy`, `pv.energa_storage` — `tenant_id` 2nd ⇒ usable only when the timestamp is
  also constrained
- `costs.energa_bills`, `costs.energa_tariff`, `tenant.profile` — PK only

Every `WHERE tenant_id = :t` in the database is a sequential scan across *all* tenants.

### 3. The range predicate is not sargable

```sql
-- setup/db/functions/pv/f_in_range.ddl.sql:7-8
range_begin IS NULL OR range_end IS NULL
OR (ts::date >= range_begin AND ts::date <= range_end)
```

`ts::date` wraps the column. `pv.f_get_tenant_stats` calls this, and `f_get_tenant_stats` is what every
dashboard page calls. It scans the tenant's whole history — approximately 26,000 rows for three years —
and its three CTEs mean four scans.

### 4. Granularity is recomputed per row

```sql
-- setup/db/functions/pv/f_date_trunc.ddl.sql:6-8
to_timestamp(extract(epoch from DATE_TRUNC(
  CASE WHEN f_range_end - f_range_begin <= interval '7 days'  THEN 'hour'
       WHEN f_range_end - f_range_begin >  interval '365 days' THEN 'week'
       ELSE 'day' END, f_ts)))
```

with `f_range_begin`/`f_range_end` parsed from `VARCHAR`. Both chart queries use it as `GROUP BY 1`:

```sql
-- app/resources/sql/pv/produced_consumed.sql:2-4
1000*extract(epoch FROM pv.f_date_trunc(hour,
       CAST(:period_start AS varchar), CAST(:period_end AS varchar)))::BIGINT AS x
```

So the bucket expression is in the grouping key, evaluated per row, with two text casts per row. A
one-year range costs the same as a five-year range because the range never narrows anything.

### 5. The completeness views scan everything

```sql
-- setup/db/views/pv/v_energa_dates.ddl.sql
SELECT ts::date AS day, tenant_id FROM pv.energa
WHERE (zone_1 >= 0 OR zone_2 >= 0 OR zone_3 >= 0)
GROUP BY 1,2 HAVING COUNT(ts) >= 2*24
```

Un-materialized. `pv.f_full_last_day` and `pv.f_full_first_day` both call
`MIN(MAX(day))`/`MAX(MIN(day))` over `v_solaredge_dates UNION v_energa_dates`, so the storage page's
date picker costs a full `GROUP BY` over `pv.solaredge` (~105,600 rows at 15-minute resolution for
three years) plus one over `pv.energa` (~52,800). `app/dashboard.py:238` evaluates
`get_last_full_day` as a render argument, so it happens on every render.

### 6. The ingest recomputes history

- `pv.f_energa_combined` — `SUM(CASE WHEN producer…)` over **all** `pv.energa` rows plus
  `row_number() OVER (ORDER BY DATE_TRUNC('HOUR', en.ts) ASC)` — a full sort of every energa row the
  tenant has, per sync.
- `pv.f_energy` — three full materialisations (`cte_solaredge`, `cte_energa_storage`, and
  `f_energa_combined`) and two `FULL JOIN`s over the entire history, per sync. `sync_energy.sql` then
  discards everything with `WHERE hour > (SELECT MAX(hour) …)`.
- `pv.f_energa_storage` — a recursive CTE whose recursion offset is
  `(SELECT COUNT(*) FROM pv.energa_storage WHERE tenant_id = …)` (line 110), and which scans
  `pv.energa` twice (lines 23 and 108).
- `app/db.py:159-180` `sync_energy_storage_daily` — a Python `while` loop issuing **31 separate
  round-trips** per tenant per sync, each calling `pv.f_sync_energy_storage_daily`, which contains
  `DATE(hour) = f_date` twice — non-sargable, so a full scan of `pv.energy` per day.

So: a daily sync recomputes three years of history in about four places, then throws most of it away.

### 7. Per-render overhead

```python
# app/fn.py:23, inside render()
demo_tag = ProfileModel.is_demo_tenant(current_user.tenant_id)
```

One `SELECT` on every rendered page in the application, including error pages.

### 8. The correctness defects found while tracing

- `setup/db/functions/public/f_first_last.ddl.sql:4-5,15-16` — `f_first_agg`/`f_last_agg` return
  `$1`/`$2`, i.e. first and last in *scan* order, and are declared `IMMUTABLE STRICT PARALLEL SAFE`.
  Used as `f_last(es.in_storage)` inside `GROUP BY` (`pv/in_storage.sql:5`) and for
  `acc_consumed`/`acc_produced` (`costs/energa_bills_estimate.sql:2-3`). Under a parallel plan the
  result is whichever row the worker saw last.
- `app/resources/sql/costs/energa_bills_estimate.sql:22-24` and
  `setup/db/functions/pv/f_energa_storage.ddl.sql:112-113`:
  
  ```sql
  p.valid_to IS NULL OR (p.valid_from >= es.hour AND p.valid_to <= es.hour)
  ```
  
  A row matches only if it *straddles* the hour. Should be `p.valid_from <= es.hour AND (p.valid_to IS
  NULL OR p.valid_to > es.hour)`. As written `vstorage_coef` is usually `NULL` and the estimate
  under-counts.
- `setup/db/functions/pv/f_get_energy_age.ddl.sql:52` — `pv.f_full_last_day(2)`.
- `setup/db/functions/pv/f_calculate_energy_age_incremental.ddl.sql` — named "incremental", but
  lines 28-61 are the same recursive CTE with `LIMIT 1` per step and `v_max_recursion := 10000` as
  `f_get_energy_age`. Only the target-value lookup got cheaper.

### 9. Dead code confirmed during the trace

`pv.f_all_ranges_back`, `pv.f_get_tenant_stats_history`, `pv.f_get_energy_age` (only reachable through a
query resource nothing calls), `app/resources/sql/get_energy_age.sql`,
`app/resources/sql/needs_action_check.sql`, `app/db.py:227-236 reset_data_since`,
`src/sql/*.sql`, and `app/resources/sql/demo/generate_pv_{solaredge,energa}.sql` which call
`pv.f_randomizeAVG` — a function defined nowhere; only `pv.f_randomize` exists.

## Goals / Non-Goals

**Goals:**

- A five-year dashboard range renders within the budget, and the budget is a test.
- Cost scales with the size of the *requested range*, not with total history held.
- Cost scales with the number of tenants *for that tenant's rows*, not across all tenants.
- The warning indicator is still shown, and is still correct.
- Every correctness defect found while tracing is fixed and pinned.

**Non-Goals:**

- Caching the rendered page or the chart response. The queries are the problem; a cache in front of
  them makes the problem invisible and adds invalidation.
- Replacing ApexCharts or redesigning the dashboards. `app/templates/macros/apexchart.html` is fine.
- Speeding up the *initial three-year sync*. It is slow because it scrapes 15-minute data day by day
  (`app/sync.py:161-179`); that is a property of the upstream API. The change makes each incremental
  sync cheap, which is the frequency that matters.
- Rewriting the virtual-storage state machine in `pv.f_energa_storage`. It encodes Polish net-metering
  law including the pre- and post-April-2022 branches, and it is correct. It is made incremental; it is
  not redesigned.
- `pv.f_energy_bills_compared`, which is orphaned. `cost-and-savings-engine` decides its fate.

## Decisions

### Index `tenant_id` first, and add the timestamp as a second column

**Chosen**: `CREATE INDEX ... ON pv.<table> (tenant_id, <timestamp>)` for `pv.energa`, `pv.solaredge`,
`pv.energy`, `pv.energa_storage`; `(tenant_id, selected_date)` on `pv.energy_age`;
`(tenant_id, valid_from)` on `costs.energa_tariff`; `(tenant_id, period_start)` on `costs.energa_bills`.

**Alternative considered**: a `BRIN` index per table.

**Rejected** because BRIN suits append-ordered physical data with large correlation, and while
`pv.energa` *is* append-ordered, the queries filter by tenant and then by range, which a btree serves
directly. BRIN would also return false positives requiring heap rechecks.

**Why the timestamp second and not first**: the existing primary keys already lead with the timestamp.
Adding `(tenant_id, ts)` alongside `PRIMARY KEY (ts, producer, tenant_id)` gives the planner two
usable orders — tenant-then-time for tenant-scoped ranges, and time alone for cross-tenant windows —
without replacing a primary key.

**On index count**: this adds six indexes on tables whose growth is roughly 105,600 + 52,800 + 26,400 +
26,400 rows per tenant per three years. That is a real write cost on the insert path. It is accepted
because the alternative is paying it as a sequential scan on every page view, forever.

### Make the predicate sargable; compute granularity once, in Python

**Chosen**: `pv.f_in_range` compares `ts >= range_begin AND ts < range_end + interval '1 day'` against
`TIMESTAMP` bounds rather than comparing a cast column to a date. Granularity is chosen in Python by
the same rule the SQL function uses — at most 7 days is hourly, more than 365 days is weekly, otherwise
daily — and passed as a bound parameter. `pv.f_date_trunc` becomes `DATE_TRUNC(:granularity, hour)`.

**Why in Python rather than in SQL**: the rule is three comparisons on two timestamps. Doing it in SQL
puts a CASE expression in the `GROUP BY` key, which is what makes the current query expensive. Doing it
once in Python removes it from the grouping key entirely and makes the rule testable without a database.

**Why `ts < range_end + 1 day` and not `<= range_end`**: the existing function compares dates, so a
`range_end` on 3 March includes all of 3 March. With a timestamp column, `<=` would cut at midnight. The
half-open form preserves the existing semantics exactly — which matters, because changing them would
change every number on the dashboard.

### Replace the completeness views with an incrementally maintained rollup

**Chosen**: a `pv.source_day(tenant_id, day, source, row_count)` table, maintained by the ingest after
each day's rows are inserted, with a backfill from the existing data. `pv.f_full_last_day` and
`pv.f_full_first_day` become single `MAX(day)`/`MIN(day)` lookups against it.

**Alternative considered**: a materialized view with a unique index, refreshed on demand.

**Rejected** because the refresh would still recompute over the whole table unless refreshed
incrementally, and an incrementally-refreshed matview needs the same maintenance logic as a plain
table while adding a dependency on the refresh succeeding.

**Backfill cost is unavoidable once**: computing it needs the scan the views do today. It happens once,
in the migration, against a quiesced ingest.

### Compute the sync check on the write path, store it, read it on the page

**Chosen**: the check runs at the end of a sync, its result is written to a small status table, and
pages read that row. The page also has a staleness rule: if the stored result is older than a declared
maximum age, the indicator says so rather than showing a value that may no longer hold.

**Alternatives considered**:

- *Cache with a time-to-live.* Rejected: a TTL is a guess about when the answer changes, and a cache
  miss puts the full query back on the request path — which is the latency spike that matters most.
- *Split it into a cheap part and an expensive part.* Rejected in part: the `needs_bills` half genuinely
  is cheap (it only looks at `costs.energa_bills`). The write-path approach covers both and needs no
  judgement about which is which.
- *Drop the indicator.* Rejected: it tells a user their bill figures are stale, which is worth knowing.

**The staleness rule matters and is not optional**: a stored value read without it would be worse than
the slow computation, because it would be confidently stale. If the result is older than the declared
maximum age — or no result has ever been computed — the page says the status is unknown.

### Make the ingest genuinely incremental, per function

**Chosen**, per function:

- `pv.f_energa_combined` — accepts a start bound and aggregates only energa rows at or after it.
- `pv.f_energy` — the derived rows are produced only for hours after the last hour already stored, so
  the three full materialisations become three bounded ones.
- `pv.f_energa_storage` — the recursive CTE already seeds from stored state; its start bound becomes the
  last stored hour rather than the beginning of history, and the two scans of `pv.energa` become two
  scans of the bounded window.
- `pv.f_sync_energy_storage_daily` — one statement for a date range instead of one per day, with
  `hour >= f_day AND hour < f_day + 1 day`.

**The key observation**: `sync_energy.sql` already discards everything below the last stored hour. The
work is done and then thrown away. Moving the bound inside the function changes a three-year
computation into a one-day one with no change in output.

**Risk acknowledged**: this changes where the boundary is computed, and an off-by-one silently drops an
hour. The regression test compares incremental output against a full recomputation over a seeded range
for several tenants, which is the only way to catch that.

### Set-based daily sync, one round-trip

**Chosen**: replace `app/db.py:159-180`'s 31-iteration Python loop with a single call taking a date
range. 31 round-trips at ~1 ms each is not the latency problem — the full scan inside each one is — but
one statement is both faster and simpler.

### Stop the shared render helper from querying

**Chosen**: the demonstration-tenant check moves to per-request caching on the request-scoped context,
computed once and reused. It is called from `app/fn.py:23` on every page, from
`app/profile.py:105` on every login page render — which can *create* a demo tenant — and from
`app/costs.py` on every bill and tariff write.

**Why per-request caching rather than removing it**: the value is genuinely needed by the templates, and
removing it changes behaviour. Caching it on the request context is one line and removes the query from
all but the first render of a request.

### Make order-dependent aggregates correct, not just fast

**Chosen**: `f_first`/`f_last` are reimplemented to be order-independent — `f_last` becomes an ordered
aggregate taking a sort column, or the callers are changed to use a window function or a
`DISTINCT ON` subquery. They are declared `PARALLEL SAFE` only once they actually are.

**Why not simply drop `PARALLEL SAFE`**: that fixes the wrong-plan risk but leaves results that depend
on scan order, which is a latent wrong answer under any plan change. `pv/in_storage.sql:5` uses
`f_last(es.in_storage)` per bucket to report the storage level at the end of each bucket — a value that
must come from the bucket's last row.

### Fix the inverted validity predicate, and accept the number change

**Chosen**: correct the predicate in both files and state the consequence.

**The numbers change.** `sent_to_vstorage` and `active_energy_excise` in the bill estimate were
computed with a `NULL` `vstorage_coef` for most rows, so they were understated. After the fix they will
be larger. This must not be done quietly: `cost-and-savings-engine` consumes these figures, and a
bill-estimate change that looks like a bug will be reported as one. The migration notes and the
changelog entry say what changed and why.

### Refresh the chart without reloading the page

**Chosen**: the date picker's change handler requests only the chart endpoint and updates the series,
rather than reloading. Today `paiku-datepicker.js` reloads, so every range change re-runs
`f_check_sync` and the full statistics aggregate.

**Bounded scope**: the header's summary figures still require the page. Two options: leave them stale
until reload, or add a small summary endpoint. Adding the endpoint is better and is small — it is one
query and one render fragment. It is in scope.

### Delete the dead code

**Chosen**: delete the two orphan range functions, the two orphan query resources, `reset_data_since`,
the `src/sql` scratch files, and the two demo query files calling a nonexistent function. Dropping a
function requires a migration, so each deletion is paired with one.

**Why now rather than in a cleanup pass**: `pv.f_all_ranges_back` is a recursive walk calling
`f_valid_range` per step and `pv.f_get_energy_age` recurses with a `LIMIT 1` per step. Code that
expensive and unreachable is a trap for the next reader, who will assume it is load-bearing.

## Risks / Trade-offs

- **Six new indexes slow the insert path** → accepted and quantified. Inserts are batched by
  `app/db.py:19-45` and run at most once per sync cycle per tenant, so the cost lands where the sync
  already dominates.
- **Index creation locks the tables** → use `CREATE INDEX CONCURRENTLY` outside a transaction, which
  means the migration cannot be a single transactional Alembic revision. Split it: a
  `CONCURRENTLY` step in the runbook plus a revision that records it. The alternative is a maintenance
  window with the ingest stopped, which is simpler and is what the runbook assumes.
- **Incremental computation can drift from full recomputation** → the regression test computes both ways
  over a seeded range for several tenants and requires equality. This is the single most important test
  in the change.
- **The rollup backfill needs a quiesced ingest** → sequenced as the runbook's first step, before the
  cutover gate.
- **Moving the sync check to the write path means it does not run if syncs stop** → that is the point,
  and the staleness rule makes it visible: no recent result means the indicator says unknown rather than
  showing an old answer.
- **Fixing the validity predicate changes stored figures** → stated above; recorded in the migration
  notes and the changelog, and cross-referenced from `cost-and-savings-engine`.
- **A five-year multi-tenant fixture is a lot of test data** → generated rather than committed, with a
  fixed seed so the numbers are reproducible, and generated once into a volume the test suite reuses.
- **Index-related plans are data-dependent** → the budget test asserts round-trip count and wall time,
  not a specific plan shape. A test asserting "uses an index scan" breaks when the optimiser finds
  something better.

## Migration Plan

1. **Land the correctness fixes first**, before any optimisation, so the regression test compares against
   a known-correct baseline rather than against two wrong answers. Fix the validity predicate, the
   `PARALLEL SAFE` declarations and the hardcoded tenant identifier; note the resulting figure change.
2. **Land the regression test** that compares incremental computation against full recomputation over a
   seeded range. It passes on the current code, which is what makes it a usable gate.
3. **Add indexes concurrently**, with the ingest stopped. Verify with the planner's own reporting that a
   tenant-filtered range query is now an index scan.
4. **Make the predicates sargable** and move granularity to Python. Verify the one-year range is
   measurably cheaper than the five-year range — that ratio is the proof the range is finally narrowing
   something.
5. **Backfill the daily rollup** with the ingest quiesced, switch `f_full_last_day` and
   `f_full_first_day` to it, verify the returned dates are identical.
6. **Move the sync check to the write path**, run it once for every tenant, verify the stored result
   matches the current function's result, then switch the pages to read it.
7. **Make the ingest incremental**, gated at every step by the regression test.
8. **Set-based daily sync**, then **per-request caching of the demo-tenant check**, then **chart refresh
   without reload**.
9. **Delete dead code**, one paired migration per function.
10. **Enable the budget test** in continuous integration.

Rollback at each step is a redeploy of the previous tag; the only irreversible step is the rollup
backfill, and it is additive, so rolling back means switching back to the views.

## Open Questions

None. The decisions that could reasonably have gone another way — btree rather than BRIN, granularity
in Python rather than SQL, a rollup table rather than a materialized view, the write path rather than a
cache, and deleting rather than keeping the dead code — are settled above, and none changes the specs
or the task breakdown.
