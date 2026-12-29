## Why

The project has **no automated tests of any kind**. This was verified exhaustively rather than assumed:
there is no `tests/` directory, no `conftest.py`, no `pytest.ini`, no `tox.ini`, no `noxfile.py`, no
Playwright or Cypress configuration, and `grep` for `pytest|unittest|TestCase|def test_` across the
repository matches only the word "test" inside vendored JavaScript and inside Polish words. `requirements.txt`
contains no test dependency. `package.json`'s test script is the `npm init` stub
`"test": "echo \"Error: no test specified\" && exit 1"`. `.vscode/launch.json:115-132` even contains a
debug configuration named "Paiku test load" that runs `flask data test` — a command that does not exist.

There is also nothing to run tests *against*. The schema is created by `DB.create_all()` at
`app/__init__.py:98` rather than by migrations, `pv.energy_storage_daily` exists in production with no
migration at all, and `configuration/paiku_base.py:93-107` opens the gitignored file
`configuration/dashboard_uuid.csv` at *import* time — so importing the application in a clean checkout
raises `FileNotFoundError` before a single line of test code runs. The database functions are loaded by
`setup/init-paiku-db-fv.sh` with a `find`, so their load order is unspecified and
`f_energa_storage.ddl.sql` depends on `f_energa_combined.ddl.sql` having loaded first.

The consequence is not abstract. Two changes in this plan found defects by reading rather than by
testing: `app/costs.py` loads and deletes bills and tariffs with no tenant predicate and reassigns
`tenant_id` on update, so one tenant can adopt another's bill; `pv.f_check_sync` runs on every page load
and performs a 26,000 × 26,000 join to produce two booleans; the `tenant.power` validity predicate is
inverted so the bill estimate under-counts. Every one of those was found by inspection, and there is
nothing that would have caught any of them being reintroduced. Six of the ten changes in this plan are
fixes to defects of exactly this class.

## What Changes

- A real database in every test run. PostgreSQL, never a substitute, because the queries under test use
  window functions, recursive common-table expressions, `generate_series`, timestamp bucketing and
  parallelism declarations that a substitute would either not support or evaluate differently.
- A test configuration path that does not read the development configuration, does not require a
  hand-generated `config.py`, and does not read a gitignored file at import time.
- Fixtures that build tenants, users, bills and tariffs deterministically, plus a seeded multi-tenant
  energy dataset built by the demo generator the project already ships, so tests have realistic data
  without committing it.
- A unit suite over the pure logic: chart option merging, energy and currency formatting, encryption
  round-trips, date-range normalisation, the granularity rule, and the cost arithmetic.
- An integration suite against a real database: the ordered database objects load, the migration head
  matches the models, the database functions return expected values, tenant isolation holds, and the
  savings calculation reconciles against a hand-computed figure.
- An end-to-end suite driving a real browser through registration, confirmation, login, both
  dashboards, the bill and tariff forms, the savings page and password reset — asserting that charts
  render, not merely that pages return success.
- Repository-invariant tests: licence headers and consistency, no dangling symlinks, no machine-specific
  paths, badge policy, documentation paths, markdown, shell scripts, and the presence of every
  database function a query resource references.
- Determinism: no test may reach the network or depend on the wall clock. The ingest client is stubbed
  and the clock is controlled, so a test run produces the same result at 03:00 and at 15:00.
- A single command that runs the same checks in the same order as continuous integration, so "green
  locally" and "green on the pipeline" mean the same thing rather than approximately so.
- A coverage measure that ratchets rather than cliffs: the threshold rises and never falls, so coverage
  improves and cannot be traded away for a green build.
- Continuous integration extended to run each of these as a separate job, so a failure says which kind
  of problem it is.

## Capabilities

### New Capabilities

- `test-infrastructure`: the project has a test harness that runs deterministically against a real
  database, builds its own fixtures, cannot reach the network, does not depend on the wall clock, and
  can be run identically locally and in continuous integration.
- `automated-testing`: unit, integration and end-to-end suites exist with stated scope, and every defect
  class identified during analysis has a test that fails against the current code.
- `continuous-integration`: every check runs as a named job that reports which kind of failure occurred,
  and the local command runs the same checks in the same order.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **New**: `tests/` with unit, integration, end-to-end and repository-invariant suites; `conftest.py`;
  test dependencies; a local check script; an end-to-end configuration; a seeded fixture generator; a
  coverage configuration; new CI jobs.
- **Changed**: `app/__init__.py` (test-configuration path, and the `__create_app(test_config=None)` hook
  that already exists is used rather than replaced), `configuration/paiku_base.py` (stop reading a
  gitignored file at import time; make the test mode explicit), `package.json` (the stub test script
  becomes a real delegation).
- **Depends on**: `dockerize-and-migrate-deployment` for the throwaway-database orchestration file, so
  the end-to-end environment is the same one a contributor runs locally. Until that lands, the harness
  provisions its own database.
- **Sequencing**: this change should land before `security-hardening` and `dashboard-performance`, so
  their fixes and their budget tests land with a harness rather than with an ad-hoc script. The tenant
  isolation tests in particular are what prove the `costs.py` fix, and they are much easier to write
  against fixtures that already exist.
- **Scale honesty**: the seeded dataset is generated, not committed, and the end-to-end suite runs
  against a browser rather than thousands of parallel shards. The suite is sized for a single
  developer, not for a large team.
