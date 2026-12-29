## Context

See proposal.md — Why. What the current deployment actually is, and what is wrong with it:

| Artefact | Content | Problem |
| --- | --- | --- |
| `install.sh` | 23 lines | branches print the opposite of what they do; `exit 1` at line 14 after writing `config.py`, so a first run never reaches env or database init |
| `setup/install-paiku.sh` | 51 lines | installs `openbabel`, `webpack`, `babel`, `XQuartz` — all unused; macOS and Ubuntu branches diverge |
| `setup/install-paiku-env.sh` | 26 lines | gates on exactly `3.10.0` via `sort -rV`, then runs `virtualenv -p python3.9 .env`; 3.9 is end-of-life |
| `setup/init-paiku.sh` | 36 lines | probes for `psql` via `sudo -u postgres psql -l`, creates the database, runs two grant scripts, calls the CLI, runs the DDL loader |
| `setup/init-paiku-db-fv.sh` | 17 lines | `find setup/db -name "[fv]_*.sql"` then `psql -f` each — **unordered** |
| `setup/grant-rights.sh` | 22 lines | `source`s `configuration/params.py`, a **Python** file, from `sh`; requires `envsubst` from gettext; needs an alias exported by the caller |
| `setup/systemd/system/paiku.service` | 14 lines | `User=www-paiku`, `WorkingDirectory=/opt/paiku.eu/paiku` |
| `paiku.ini` | 26 lines | `socket = /run/paiku/paiku.sock`, `http = 127.0.0.1:5001`, `processes = 3`, `threads = 2`, `harakiri = 60` |
| `setup/nginx/sites-available/paiku.eu` | 56 lines | `uwsgi_pass unix:/opt/paiku.eu/paiku/paiku.sock` — **does not match `paiku.ini`**; commented `proxy_pass http://127.0.0.1:5000` fallback, wrong port |
| `setup/crontab` | 2 lines | `05 * * * * /opt/paiku.eu/paiku/ingest_measures.sh` |
| `ingest_measures.sh` | 23 lines | `cd /opt/paiku.eu/paiku/`; writes `$TENANT_ID` into the lock file **without ever setting it**, so it writes an empty lock |
| `paiku-cli.sh` | 13 lines | exports `FLASK_ENV=development FLASK_DEBUG=1` in the cron path; passes `$1..$8` and **drops `$9`** |
| `app/sync.py:217-268` | 52 lines | `run_sync()` is `while __one_sync(): sleep(random(10,60))` — a loop with no exit condition, run from cron |
| `app/sync.py:161-179` | 19 lines | per-day loop, 2 HTTP scraper calls + 2 inserts per day; a three-year initial sync is ~1100 iterations, ~4400 requests |

The DDL ordering problem is concrete. `setup/db/functions/pv/f_energa_storage.ddl.sql` calls
`pv.f_energa_combined`, so `f_energa_combined.ddl.sql` must apply first — `find` gives no such
guarantee. `f_energa_storage.ddl.sql:1` starts with a bare `DROP FUNCTION pv.f_energa_storage(...)`
with no `IF EXISTS`, which fails on a clean database. `public/f_first_last.ddl.sql` uses
`CREATE AGGREGATE` at lines 7 and 18, which fails if the aggregate already exists. `pv/demo/f_randomize.ddl.sql`
defines `f_randomize`, while `app/resources/sql/demo/generate_pv_*.sql` call `pv.f_randomizeAVG`, which
does not exist anywhere.

Session state is filesystem-backed (`SESSION_TYPE = 'filesystem'`, `configuration/paiku_base.py:21`), so
a container needs a volume for `flask_session/` or every restart logs every user out.

Schema creation is `DB.create_all()` at `app/__init__.py:98`, not Alembic. So `pv.energy_storage_daily`
exists in production with no migration — `migrations/versions/e3a57ca217d0_add_energy_storage_daily_table_and_.py`
has an `upgrade()` that is `pass`. `setup/db/mk.users.sql` creates schemas `pv`, `tenant`, `bills`,
`service`, `task` — **no `costs`** — while `setup/db/grant-rights.sql` grants on `costs`. And the
`bills` → `costs` rename was never implemented: `migrations/versions/d5109a5c816f_.py` adds columns to
`costs.*`, so the two disagree.

## Goals / Non-Goals

**Goals:**

- The environment is a build artefact, reproducible from a clean checkout with one command.
- Every initialisation step runs in a declared order, exactly once, and is safe to re-run.
- There is a throwaway environment a test suite can create, seed and drop.
- The image is small and carries no build tooling, no local-only material and no secrets.
- The bare-metal installation can be migrated with a verified database copy and a rollback that does
  not need a re-import.

**Non-Goals:**

- Deleting the bare-metal path. It keeps working and stays documented as legacy.
- Kubernetes, a service mesh, or more than one application replica. paiku has one writer to the
  database per tenant and a filesystem-backed session store; a second replica needs both of those
  changed first.
- Replacing uWSGI. It is a reasonable application server and is already the incumbent; the change is
  where it runs, not which one. Replacing it with gunicorn is tempting because the container ecosystem
  expects it, and is a separate decision.
- Auto-scaling, blue-green cutover, and automated database failover. Out of scope for a single-host
  application with one database.
- Building an image for the *legacy* path. If the image works, the legacy path is only a rollback
  target.

## Decisions

### Two orchestration files: deployment and test

**Chosen**: `docker-compose.yml` for the deployment shape, and a separate `docker-compose.e2e.yml`
overlaying a throwaway database and a seeded application for the end-to-end suite.

**Alternative considered**: one file with profiles.

**Rejected** because the two have genuinely different requirements — the test one needs a database
that can be dropped, a schema created from scratch and a demo dataset generated, none of which should
be possible by accident against the deployment. An overlay makes the test additions visible as
additions rather than as conditionals inside the deployment definition.

**Why this matters more than it looks**: paiku has no tests because there is no environment to run
them in. This file is the precondition for the entire `test-suite` change.

### One-shot ingest service, supervised, replacing the infinite loop

**Chosen**: the background service runs one ingest cycle per container start and exits; the
orchestrator's restart policy runs it again on a schedule. `PVStatsSync.run_sync()` gains a bounded
mode.

**Reasoning**: `app/sync.py:265-268` is `while __one_sync(): sleep(random(10,60))`. Under a supervisor
that has its own restart policy, the loop defeats it: a hung scrape becomes invisible, and `harakiri`
does not apply outside a request. A one-shot service that exits is supervised, restartable, and its
logs are per-cycle rather than interleaved across a month.

**Honest counter-argument**: one container start per cycle is slower — the interpreter and imports load
each time. At one cycle an hour that is a rounding error against a scraper that sleeps a second per
call, and it buys real supervision.

### Entrypoint does the initialisation, in a fixed order, idempotently

**Chosen**: an entrypoint that waits for the database, applies Alembic migrations, then applies the
database functions, views and grants from an explicit ordered manifest, then exits into the application
server. A marker records that initialisation completed, and each step is individually re-runnable.

**Rejected — running the loader on every start unconditionally.** It is the honest default, but it
means every restart re-runs 20+ `psql` invocations and any step with a non-idempotent statement fails
the restart. The manifest plus per-step idempotency gives both properties: restart is cheap, and a
step that is *not* idempotent is a bug the manifest makes visible.

**Why an explicit manifest rather than a sorted directory walk**: `f_energa_storage` depends on
`f_energa_combined`. A directory walk cannot express that. An ordered list can, and a check can verify
that every function's dependencies appear earlier in the list.

### Make the DDL idempotent, because containers restart

**Chosen**: every function file becomes `DROP ... IF EXISTS` then `CREATE`, aggregates become
`CREATE OR REPLACE` or guarded creates, views become `CREATE OR REPLACE VIEW`, and grants become
conditional. The schema mismatch — `mk.users.sql` creating `bills` while the models use `costs` — is
resolved by making `mk.users.sql` create the schema the models actually use, and a migration reconciles
an existing installation.

**Why this is in this change and not a cleanup**: it is a direct consequence of container restart
semantics. A file that fails on the second application is not a tidiness problem in a deployment that
restarts containers.

### Non-root, multi-stage, and an intentionally small build context

**Chosen**: a builder stage installs the build dependencies and compiles wheels; the runtime stage
copies only the virtual environment and the application, and runs as a non-root user with a writable
data directory it owns. A `.dockerignore` excludes the virtual environment, caches, the indexer output
directory, the local-only directories, the agent tooling and version-control metadata.

**Why the context matters operationally**: Docker sends the entire non-ignored context to the daemon on
every build. In iqoqo the largest offender was the indexer output directory, and excluding it cut real
time off every build. `graphify-out/` and `.venv/` will do the same here.

**Secrets in the image**: the image carries no configuration file with real values. `config.py` and
`configuration/params.py` are generated at start-up from environment variables, and both are
gitignored, so they cannot be copied in by accident.

### One replica, and why that is a requirement rather than a default

**Chosen**: a single application replica.

**Reasoning**: session state is filesystem-backed, so a second replica serves a session cookie to a
user who then lands on whichever replica did not write it. And the ingest path takes a
class-level `threading.RLock` (`app/sync.py:24-25`) plus a file-based `.tenant.lock` guard
(`sync.sh:11-19`) — both of which are per-process and per-host. Two replicas means two independent
ingest loops against one database. This is recorded as a constraint on scaling, not as a preference.

### Migration: verify the copy, verify the output, keep the rollback

**Chosen**: a runbook with these gates, in order.

1. Quiesce the old ingest and confirm no sync is running.
2. Take a consistent database copy while quiesced and verify it by row counts per table and by a
   checksum of the most recent `pv.energy` day.
3. Start the new stack against the copy, on a different port, with a hostname that is not yet public.
4. Run the application against the copy and compare its dashboard figures and its bill estimates
   against the old deployment's, for the same date range.
5. Run one ingest cycle against the copy and confirm new rows appear.
6. Switch the hostname. Only now stop the old deployment — leaving it stopped-but-retained, because
   pointing the hostname back is the rollback and that costs nothing while it exists.

**Why row counts are not sufficient verification**: they prove the copy is complete, not that the
application reads it correctly. Step 4 is the one that catches a wrong `costs` schema or a missing
function, which is exactly the class of defect this migration is most likely to hit.

**Rollback**: switch the hostname back. The old deployment is untouched — it is stopped, not
decommissioned — so no re-import is needed. Only after the new stack has run a full day and produced
correct data does the old installation get decommissioned.

### Backups as a service, because there are none today

**Chosen**: a scheduled backup service writing a compressed dump to a mounted volume with a retention
window, and a documented restore procedure.

**Rejected — documenting `pg_dump` in the runbook and leaving it manual.** A manual backup before a
migration is a backup that happens once, correctly, and then never again. The existing deployment has
no backup at all, which means the migration described above is the highest-stakes data operation this
project will ever perform with no way back.

## Risks / Trade-offs

- **The Alembic chain may not reproduce the production schema**, because `DB.create_all()` creates
  tables no migration contains → the migration set is reconciled before cutover: a migration is added
  for `pv.energy_storage_daily`, the `bills`/`costs` discrepancy is resolved in favour of `costs`, and a
  check asserts that the migration head produces the same schema as the models. Verified against a
  freshly created database, not against production.
- **The ingest's per-day loop makes the first containerised sync slow** — a three-year initial sync is
  ~1100 iterations with two scraper calls each → it runs as a supervised long-running job with
  progress visible, not as a startup step. The startup step only schedules.
- **The `costs` schema fix changes an existing installation's schema** → a migration that renames or
  creates rather than drops, verified on a copy first, and the runbook's step 4 is the gate.
- **A smaller build context means a file added to `.dockerignore` stops reaching the image
  silently** → the entrypoint verifies a small manifest of files it must find, so a wrongly ignored
  source file fails at boot rather than producing an image that silently lacks it.
- **Dropping the systemd unit removes the single-host rollback** → it is not dropped in this change.
  The legacy path stays installed and startable throughout.
- **Flask-Session's filesystem store writes into the image's data directory** → the directory is a
  volume, created with the right ownership by the entrypoint, and its absence is a health-check failure
  rather than a per-user logout.

## Migration Plan

The in-image initialisation order is:

```text
wait for database (bounded, with a clear timeout message)
  -> Alembic upgrade to head
  -> ordered DDL manifest: schemas -> grants -> public functions -> public views
                            -> pv functions -> pv views -> demo functions
  -> seed reference data (idempotent)
  -> mark initialisation complete
  -> exec application server
```

The runbook is `## Migration Plan` above; the phases are:

1. Reconcile the migration set and verify it on a fresh database.
2. Build and push the image from CI.
3. Bring up the stack against a copy of production on a non-public hostname and verify.
4. Cut over by switching the hostname; leave the old deployment stopped, not removed.
5. Decommission the old deployment only after a full day of correct output.

Rollback at any point is switching the hostname back, because the old deployment is never modified.

## Open Questions

None. The four decisions that could reasonably have gone another way — two orchestration files versus
profiles, one-shot ingest versus a supervised loop, an explicit DDL manifest versus a sorted walk, and
single replica — are settled above, and none changes the specs or the task breakdown.
