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

## 1. Unblock loading the application

- [x] 1.1 Stop `configuration/paiku_base.py:93-107` reading `configuration/dashboard_uuid.csv` at import
      time, reporting the dashboard-embedding feature as unconfigured when the file is absent, and
      verify the application package imports in a clean checkout with no development configuration file
      present
- [x] 1.2 Split `DEBUG` from the production marker in configuration, and verify a test configuration can
      set debug without a production marker while a production-marked configuration with debug enabled is
      refused
- [x] 1.3 Add a test importing the application in a temporary directory containing only version-controlled
      files, and verify it succeeds

## 2. Test configuration

- [x] 2.1 Use the existing `__create_app(test_config=None)` hook at `app/__init__.py:53` to supply a test
      configuration with an in-memory session store, the harness database URI, `TESTING = True`, mail
      capture and a fixed public URL, and verify the application constructs with it
- [x] 2.2 Add an app fixture and a client fixture built through that hook, and verify a request through the
      client reaches a route
- [x] 2.3 Declare the test dependencies separately from the runtime dependencies, and verify a clean
      install of both sets succeeds
- [x] 2.4 Replace the `package.json` stub test script with a delegation to the Python check script, and
      verify it runs the suite instead of printing `Error: no test specified`
- [x] 2.5 Remove the dead "Paiku test load" debug configuration at `.vscode/launch.json:115-132`, which
      runs `flask data test`, a command that does not exist, and verify no launch configuration references
      a non-existent command

## 3. Database harness

- [x] 3.1 Provision PostgreSQL from the harness — a container if available, otherwise a local cluster —
      and verify the harness reports what it provisioned and how
- [x] 3.2 Create a database per run and drop it on teardown, and verify a second run starts empty
- [x] 3.3 Add a test proving two runs are independent by asserting that a deliberately state-dependent
      check fails when state is left behind
- [x] 3.4 Make the suite fail rather than continue if it did not connect to PostgreSQL, and verify by
      pointing it at a non-PostgreSQL engine
- [x] 3.5 Add the session fixture for database-backed tests, and verify teardown leaves the database
      clean

## 4. Ordered, idempotent database objects

- [x] 4.1 Write the declared order file covering every object under the database directory, and verify a
      check fails if any is missing from it
- [x] 4.2 Order it so schemas and grants precede the objects referencing them, aggregates precede their
      users, and `f_energa_combined` precedes `f_energa_storage`, and verify the dependency check passes
- [x] 4.3 Make every function, view and grant re-appliable, and verify applying the declared order twice
      into the same database succeeds
- [x] 4.4 Add a check parsing every function for the objects it calls and failing when one appears later
      in the order, and verify it fails on the pre-change order
- [x] 4.5 Add a check resolving every database object named by every query resource against the
      definitions, and verify it reports the missing function that the two demo query resources reference
- [x] 4.6 Verify the harness loads the declared order as part of provisioning, so a test run never depends
      on manual setup

## 5. Schema from migrations

- [x] 5.1 Add the missing migration creating `pv.energy_storage_daily`, whose current migration's
      `upgrade()` is `pass`, and verify a fresh database at migration head has it
- [x] 5.2 Reconcile the `bills` versus `costs` schema disagreement in favour of the schema the models use,
      additively with no drops, and verify row counts match before and after on a copy
- [x] 5.3 Correct the schema-creation script to create what the models reference, and verify a fresh
      initialisation creates every schema the models use and none they do not
- [x] 5.4 Write the schema check that creates a throwaway database, applies every migration, compares
      against the models, and fails naming any difference, and verify it fails before the reconciliation
      and passes after
- [x] 5.5 Make the harness apply migrations rather than relying on application start-up, and verify the
      schema matches with the application never started

## 6. Fixtures

- [x] 6.1 Write a fixture for two tenants, each with a user, a bill and a tariff, containing only what
      those tests name, and verify it yields disjoint objects with non-overlapping identifiers
- [x] 6.2 Add a fixture providing a signed-in client for a named tenant, and verify an authenticated
      request succeeds
- [x] 6.3 Write a fixture generating a multi-tenant multi-year dataset through the existing demo
      generator, with a fixed seed, and verify two generations are identical
- [x] 6.4 Verify the generated dataset contains the requested tenant count, date span, and both production
      and consumption data, asserted rather than assumed
- [x] 6.5 Verify the generated dataset's location is excluded from version control, so a regenerated
      dataset never appears in a diff
- [x] 6.6 Add a check failing on a direct wall-clock read inside a test, and verify a controllable time
      fixture exists and is used

## 7. Unit tier

- [x] 7.1 Test the chart-option merge in `app/fn.py:139-207`, covering caller overrides, defaults, and a
      caller supplying a partial nested structure
- [x] 7.2 Test `print_kWh` and the new currency formatter for grouping, decimals, zero, negatives and very
      large values, and verify no monetary value reaches the energy formatter or the reverse
- [x] 7.3 Test the encryption round-trip in `app/enc.py` for a correct and an incorrect tenant, and verify
      a cross-tenant decryption fails
- [x] 7.4 Test the date-range normalisation in `app/charts.py:16-28` for both the default range and an
      explicit range at a day boundary, verifying the end day is included in full
- [x] 7.5 Test the granularity rule at and around each threshold, verifying at most seven days is hourly,
      more than 365 days is weekly, and everything between is daily
- [x] 7.6 Test the savings arithmetic against hand-computed figures for a covered day, a partly covered day
      and a day crossing a withdrawal limit, and verify the fixed-charge exclusion
- [x] 7.7 Test `timestamp_template` in `app/fn.py:121-137`, whose `return` inside `finally` can raise an
      unbound-local error, and fix it
- [x] 7.8 Verify the unit tier runs with no database and no browser

## 8. Integration tier

- [x] 8.1 Test that the declared order loads the database objects and that the expected functions exist,
      and verify each function returns a non-error result for a tenant with data
- [x] 8.2 Test the tenant isolation requirements: reading, updating, deleting a bill or tariff across
      tenants, and enumerating identifiers to confirm other tenants' and non-existent identifiers are
      indistinguishable, and verify these fail against the current `app/costs.py`
- [x] 8.3 Test that a synchronisation trigger for another tenant is refused and schedules nothing, and
      verify it fails against the current `app/tasks.py`
- [x] 8.4 Test that the order-dependent aggregates return equal results for equal rows supplied in
      different physical orders, and verify it fails against the current declarations
- [x] 8.5 Test that a validity-window join matches a row containing the point, does not match a row ended
      or not yet started, and does match a straddling row, and verify it fails against the current inverted
      predicate
- [x] 8.6 Test that a database function containing a literal identifier fails the identifier check, and
      verify it fails against the current `f_get_energy_age.ddl.sql:52`
- [x] 8.7 Test that a state-changing request without a request token is rejected and the handler did not
      run, and that every form template carries the token field, and verify these fail against the current
      code
- [x] 8.8 Test that a destructive action requested by a method that carries no token changes nothing, and
      verify it fails against the current route methods
- [x] 8.9 Test that an arbitrary error code selects no template and is refused, and that a forwarded
      client address from a request that did not pass the proxy is not trusted, and verify both fail
      against the current code
- [x] 8.10 Test that an emailed link uses the configured public URL rather than the request's host,
      including with a forged host header, and verify it fails against the current absolute-URL
      generation
- [x] 8.11 Test that the charts endpoint receives correct data for both dashboards against the seeded
      dataset
- [x] 8.12 Test the savings calculation against a hand-computed figure for one bill and one month, and
      verify the modelled and measured divergence check

## 9. Repository invariant tier

- [x] 9.1 Test that every source file carries the licence notice and that every artefact declares the same
      licence, and verify it fails on a headerless file and on a mismatched declaration
- [x] 9.2 Test that every agent-tooling symlink resolves by opening the target, and that no artefact is
      physically duplicated, comparing inode identity rather than contents
- [x] 9.3 Test that no deployment file contains a machine-specific path or a retired hostname, with the
      forbidden values in one committed list
- [x] 9.4 Test the README badge policy, asserting the badges are static or on the documented allowlist,
      that the dynamic ones point at this repository, and that the assertions are non-vacuous
- [x] 9.5 Test that every repository-relative path and configuration key named in the README and in the
      documentation exists
- [x] 9.6 Test the markdown lint and the shell-script lint through the shared configuration
- [x] 9.7 Test that the affected money figures carry the documented note about the corrected predicate
- [x] 9.8 Test that no navigation entry resolves to a not-found response, and verify it currently fails on
      the savings entry

## 10. Network isolation and time control

- [x] 10.1 Make the third-party clients injectable rather than constructed inside the synchronisation
      class, and verify a test can substitute them
- [x] 10.2 Write a substituted client that records its calls and returns recorded responses, and verify a
      synchronisation test asserts the substitute was called and its result used
- [x] 10.3 Test that a substituted client's failure is recorded as a synchronisation error against the
      tenant with no unhandled exception, and that no meter reading, credential or token reaches captured
      log output even with debug logging enabled
- [x] 10.4 Add a controllable time fixture and use it for token expiry, tariff boundaries, the last-full-day
      computation and deposit expiry, and verify the suite produces identical results at two different
      simulated times of day
- [x] 10.5 Run the suite once with outbound network access blocked and verify it passes, and verify a
      network attempt fails loudly rather than skipping

## 11. End-to-end tier

- [x] 11.1 Configure a browser-automation runner with one pinned browser installed on demand by the
      target, and verify the tier is not on the default local target
- [x] 11.2 Test registration, email confirmation from the captured message, and first login
- [x] 11.3 Test the dashboard loads and both charts receive data and render marks, asserting on the data
      request and the rendered marks rather than the page status
- [x] 11.4 Test the storage dashboard and a date-range change whose summary figures match a freshly loaded
      page for that range
- [x] 11.5 Test the bill form creates, edits and deletes a bill, and that the values appear in the list
- [x] 11.6 Test the tariff form creates, edits and deletes a tariff, and that the confidence marker is
      shown
- [x] 11.7 Test the savings page renders its headline, its labelled lines and its chart, and that the
      chart total equals the headline
- [x] 11.8 Test password reset end to end from the captured email link, asserting the new password
      authenticates and the old one does not
- [x] 11.9 Test the administrator tenant and user pages, and that a non-administrator cannot reach them
- [x] 11.10 Attach a screenshot and the captured logs to every failure, and verify one deliberate failure
      produces both
- [x] 11.11 Wait on observable conditions rather than fixed timeouts throughout, and verify the tier is
      stable across five consecutive runs

## 12. Check script and pipeline

- [x] 12.1 Write `scripts/run_checks.py` holding the ordered table of checks, and verify the local target
      invokes it
- [x] 12.2 Add a test comparing the shared check description against the pipeline's job list and failing on
      any difference in either direction
- [x] 12.3 Add the terse-output switch, and verify a test asserts the human-mode banners are absent in
      terse mode and present otherwise, so suppression cannot disable a check
- [x] 12.4 Extend the pipeline with a job per tier, each named for what it checks, and verify each failure
      identifies its job
- [x] 12.5 Verify no job that installs without running is counted as a gate, and add a test asserting
      which checks are strict and naming the lenient ones
- [x] 12.6 Add a concurrency group that cancels superseded runs on branches but not release runs
- [x] 12.7 Publish the reports, screenshots and captured logs as artefacts with a declared retention
- [x] 12.8 Add the coverage ratchet with a stored value, verify it fails on a decrease and on a lowered
      stored value, and verify it reports the previous and current values
- [x] 12.9 Mark the slow tiers so a deselected run reports them as deselected rather than as a pass
- [x] 12.10 Verify the whole change from a clean clone: every tier runs, every listed defect test fails
      against the current code, the local and pipeline check lists agree, and the pipeline is green