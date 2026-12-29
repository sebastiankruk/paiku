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

## 1. Image definition

- [x] 1.1 Write a multi-stage image definition with a builder stage that compiles wheels and a runtime stage that installs only runtime dependencies, and verify a clean build succeeds with one documented command
- [x] 1.2 Declare the supported Python version in the image and verify by reporting the interpreter version from inside the built image, and confirm it matches the version `setup/install-paiku-env.sh` now declares
- [x] 1.3 Add a non-root runtime user that owns the data directory, and verify the container's declared user is not root and that a session write succeeds
- [x] 1.4 Declare the project's version and the built commit as image labels, and verify a running container reports both and that a tree with no commit reports a development marker
- [x] 1.5 Write `.dockerignore` excluding the virtual environment, caches, version-control metadata, the indexer output directory, the local-only notes and archive directories, the agent tooling and every gitignored file, and verify the resulting build context is materially smaller than the repository
- [x] 1.6 Add a check comparing the image ignore file against the version-control ignore list and failing on any gitignored file that the image would include, and verify it fails on a planted file
- [x] 1.7 Add an entrypoint manifest check that asserts a small list of files the application must find is present, and verify it fails when one is excluded from the build context
- [x] 1.8 Verify no credential is baked in by searching the built image for the generated configuration files and by confirming both are produced at start-up from the environment

## 2. Ordered, idempotent database initialisation

- [x] 2.1 Write `setup/db/manifest.txt` as an explicit ordered list covering every file under `setup/db/**`, and verify a check fails if any file is missing from the list
- [x] 2.2 Order the manifest so schemas and grants precede the functions and views that reference them, with `public.f_first_last` and `public.f_month_diff` before the `pv` functions that use them, and `pv.f_energa_combined` before `pv.f_energa_storage`, and verify a dependency-order check passes
- [x] 2.3 Write a check that parses every database function for the functions it calls and fails if a called function appears later in the manifest, and verify it fails on the pre-change manifest
- [x] 2.4 Make every function file re-appliable: `DROP ... IF EXISTS` before create, and guarded creates for aggregates, and verify applying the whole manifest twice against the same database succeeds
- [x] 2.5 Make every view file re-appliable with a create-or-replace, and verify applying the manifest twice succeeds
- [x] 2.6 Make the grant scripts re-appliable, and verify applying them twice succeeds
- [x] 2.7 Replace the unordered `find` loop in `setup/init-paiku-db-fv.sh` with a loop over the manifest, and verify it applies the manifest in the declared order
- [x] 2.8 Replace the Python-sourcing `setup/grant-rights.sh` with a mechanism that reads parameter values without sourcing a Python file from `sh`, and verify it works without the `envsubst` dependency

## 3. Schema reconciliation

- [x] 3.1 Add a migration creating `pv.energy_storage_daily`, which exists in production because `DB.create_all()` made it and whose migration's `upgrade()` is `pass`, and verify a fresh database built from migrations has it
- [x] 3.2 Resolve the `bills` versus `costs` schema disagreement in favour of `costs`, which the models use, with a migration preserving every row, and verify row counts match before and after on a copy
- [x] 3.3 Correct `setup/db/mk.users.sql` to create the schema the models reference, and verify a fresh initialisation creates every schema the models use and no schema none of them references
- [x] 3.4 Write `scripts/check_schema.py` that creates a throwaway database, applies every migration, compares the resulting schema against the SQLAlchemy models, and fails naming any difference, and verify it fails before the reconciliation and passes after
- [x] 3.5 Record that schema creation happens through migrations rather than at application start-up, remove the reliance on `DB.create_all()` for production schema creation, and verify a fresh container build produces the schema without the application having started

## 4. Runtime services

- [x] 4.1 Write `docker-compose.yml` with an application service, a database service and a one-shot ingest service, each with a health check and explicit dependency ordering, and verify `docker compose config` validates
- [x] 4.2 Write an entrypoint that waits for the database with a bounded timeout, applies migrations, applies the ordered manifest, seeds reference data idempotently, records completion, and then serves, and verify each step runs in that order
- [x] 4.3 Make the entrypoint stop at the first failing step, exit non-zero, name the step, and attempt no later step, and verify by making a step fail
- [x] 4.4 Declare volumes for the session store, the logs and the database data, and verify each survives a restart of its service
- [x] 4.5 Verify the application waits for the database rather than failing when it is not ready, and verify it exits with a message naming the database after its timeout
- [x] 4.6 Verify an unhealthy service is reported as unhealthy rather than as running

## 5. Bounded ingest service

- [x] 5.1 Add a bounded mode to `PVStatsSync.run_sync()` that performs one cycle and exits, and verify a cycle performs exactly one pass and returns
- [x] 5.2 Configure the ingest service with a restart policy and a schedule so it repeats, and verify a second cycle runs after the first exits without any internal loop
- [x] 5.3 Make a failing cycle exit non-zero and make a hanging scrape terminate at its deadline, and verify both surface in the service status
- [x] 5.4 Ensure two cycles cannot overlap, and verify a second cycle waits for the first
- [x] 5.5 Verify no ingest loop is started inside the application process, and that the cron entry is replaced by the service
- [x] 5.6 Move a long initial sync out of start-up into a supervised long-running job with visible progress, and verify start-up only schedules it

## 6. Local and end-to-end environment

- [x] 6.1 Write `docker-compose.e2e.yml` overlaying a throwaway database, a freshly migrated schema and the demo data generator, and verify it comes up from nothing with one command
- [x] 6.2 Verify the end-to-end environment's data volume is distinct from the deployment's, and verify a destructive action against the end-to-end stack cannot reach the deployment's volume
- [x] 6.3 Verify the end-to-end environment tears down completely, leaving no volume behind, and verify a subsequent run starts clean
- [x] 6.4 Document the one-command bring-up and teardown in `docs/CONTRIBUTING.md`, and verify the documented commands are the ones that work

## 7. Backups

- [x] 7.1 Write a scheduled backup service producing a compressed dump to a declared location with a declared retention count, and verify a backup runs and reports size and age
- [x] 7.2 Verify each backup's integrity after writing, and verify an unverifiable backup is not counted as successful
- [x] 7.3 Verify retention removes the oldest beyond the declared count, and verify the retained count matches
- [x] 7.4 Write the restore procedure in `docs/DEPLOYMENT.md` using the same row-count and checksum verification as the migration copy, and verify it by restoring a backup into a throwaway database and comparing counts

## 8. Publish the image

- [x] 8.1 Add a job to the release workflow that builds the image, pushes it to the container registry under the released version tag and under a moving tag, and caches the build
- [x] 8.2 Add a job that builds the image on a pull request without pushing, and verify the pull request check is green for an unchanged application
- [x] 8.3 Verify the image published under the released tag is the image built from the released commit, and verify the running container's labels match the tag

## 9. Migration runbook

- [x] 9.1 Write the runbook with numbered steps, each naming its exact command, its expected output and the condition permitting the next step, and verify every named command resolves to something that exists
- [x] 9.2 Write the quiesce-and-copy step, including how to confirm no sync is running and how to confirm the ingest has stopped
- [x] 9.3 Write the copy verification step comparing row counts per table and a checksum of the most recent derived-energy day, and verify it fails on a deliberately altered count
- [x] 9.4 Write the parallel-run step bringing the new stack up on a non-public hostname against the copy, and verify the stack's services are reachable there
- [x] 9.5 Write the output comparison step comparing dashboard figures, bill estimates and last full day against the old deployment for the same date range, and verify it fails when a figure is altered
- [x] 9.6 Write the cutover step, and state that the old deployment is stopped and retained rather than decommissioned
- [x] 9.7 Write the rollback step as a hostname change plus starting the previous services, and state the re-synchronisation cost once the old deployment is decommissioned
- [x] 9.8 Rehearse the runbook end to end against a production-shaped copy in a non-production environment, and record the result with any step that needed improvisation fixed
- [x] 9.9 Document the legacy bare-metal path as legacy in `docs/DEPLOYMENT.md`, keeping it working, and verify the systemd unit and install scripts still start the application

## 10. Verification

- [x] 10.1 Verify the whole change from a clean clone: build the image, bring up the deployment shape, confirm every service healthy, confirm initialisation ran in order, confirm a page load, a chart load and one ingest cycle all succeed
- [x] 10.2 Bring the end-to-end environment up from nothing and down to nothing twice in succession, and verify both runs are clean
- [x] 10.3 Verify the schema check, the manifest completeness check, the dependency-order check, the manifest idempotency check and the image ignore check all pass