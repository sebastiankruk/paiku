## Why

The production deployment is a bare-metal Ubuntu host assembled by scripts that have drifted from what
they describe. `install.sh` exits non-zero after writing the configuration, so the environment and
database initialisation never run on a first invocation. `setup/install-paiku-env.sh` gates on Python
3.10.0 and then installs Python 3.9, which is end-of-life. `setup/init-paiku-db-fv.sh` applies the
database functions with `find`, so load order is unspecified and `f_energa_storage.ddl.sql` depends on
`f_energa_combined` existing first — the DDL cannot be relied on to apply in one pass. The systemd unit,
the uWSGI configuration, the nginx site and the crontab all hardcode `/opt/paiku.eu/paiku`, and the
nginx site's upstream socket does not match the one uWSGI creates. Rebuilding this by hand for each
change is what produced the drift, and there is no way to reproduce the production environment for a
test, which is why the project has no tests at all — nothing to run them against.

A container image makes the environment a build artefact. It also gives the test suite a database it
can create and drop, and gives the ingest job a supervisor instead of a `while true` loop with no exit
condition.

## What Changes

- A multi-stage image builds the application on a supported Python base with a declared dependency set
  and no build toolchain in the runtime layer, and runs as a non-root user.
- A container orchestration file defines the application, the database, and the background ingest as
  separate services, with a health check per service and explicit dependency ordering so the
  application does not start against an unmigrated database.
- A startup routine performs, in order and exactly once: wait for the database, apply Alembic
  migrations, apply the database functions, views and grants in a declared order with each step
  idempotent, and seed reference data. The current unordered `find` loop is replaced.
- The functions and views are made re-appliable. Several files begin with a bare `DROP FUNCTION` and
  one begins with `CREATE AGGREGATE`, neither of which succeeds twice; each becomes a
  drop-if-exists followed by create, and aggregates are created or replaced.
- The background ingest becomes a supervised one-shot-per-cycle service rather than the current
  `while True` loop in `app/sync.py:265-268` that runs from cron and can never exit cleanly.
- The proxy, the application server, the TLS termination and the certificate become container
  responsibilities, replacing the systemd unit, the nginx site and the uWSGI configuration. The
  templates from `deployment-configuration` are what get replaced here.
- Local development and end-to-end testing get their own orchestration file that brings up the
  application against a throwaway database, seeds it with the demo generator, and tears it down — the
  first environment paiku has ever had in which a test can run against something real.
- Images are built and pushed by continuous integration on a version tag, published to a container
  registry, so the deployed artefact is the artefact that was tested.
- A migration runbook takes the existing bare-metal installation to containers: how to take a
  consistent copy of the database, how to verify it, how to stop the old deployment without losing the
  ingest window, how to run the first containerised sync, how to verify it against the old one, and how
  to roll back to the previous installation.
- A backup routine for the database, which the bare-metal deployment does not have, is added as a
  container service alongside the migration runbook.
- The image's build context is kept small deliberately, with an ignore file that excludes the indexer
  output, the virtual environment, the local-only directories and the agent tooling — both to keep the
  image small and because Docker sends the whole context on every build.

## Capabilities

### New Capabilities

- `container-image`: the application is built into a reproducible image whose declared dependencies,
  interpreter and runtime user are fixed, whose build context is minimal, and which does not carry
  build tooling or local-only material into the runtime layer.
- `orchestrated-runtime`: the application, its database and its background ingest are declared as
  separate services with health checks and dependency ordering, and start-up performs every
  initialisation step in a declared order exactly once, idempotently.
- `deployment-migration`: an existing bare-metal installation can be moved to containers with a
  verified database copy, a bounded cutover, a verification step comparing the two systems' output, and
  a documented rollback that does not require re-importing data.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **New**: an image definition, an orchestration file for deployment, one for local development and
  end-to-end testing, an entrypoint, a wait-for-database step, a backup service definition, an image
  ignore file, and a migration runbook.
- **Changed**: `setup/init-paiku-db-fv.sh` and every file under `setup/db/**` become ordered and
  idempotent; `app/sync.py`'s blocking loop gains a bounded mode; `setup/install-paiku.sh`,
  `setup/install-paiku-env.sh`, `install.sh` and the systemd unit become the legacy path, documented
  as legacy rather than deleted.
- **CI**: the release workflow builds and publishes the image; `test-suite` adds the end-to-end job
  that uses the local orchestration file.
- **Depends on**: `deployment-configuration` for the topology values and the corrected install
  procedure, and for the Python version decision. `test-suite` for the end-to-end job that consumes the
  local orchestration file. `versioning-and-release` for the tag the image is published under.
- **Deliberately not in this change**: removing the bare-metal path. It keeps working. What changes is
  that it stops being the recommended one.
