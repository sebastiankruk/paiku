## Context

See proposal.md — Why. What shapes the approach:

- Six consumer sites read configuration today, and five of them are `from config import X`
  (`app/__init__.py:14`, `app/sync.py:117`, `app/ingest/energa/scraper.py:19`,
  `app/ingest/energa/__init__.py:76` and `:168`). `app/config` is also loaded wholesale by
  `paiku_app.config.from_object('config')` at `app/__init__.py:76`, so most keys are read by
  Flask, Flask-Mail and Flask-SQLAlchemy by convention rather than by name in application code.
  That convention is real and must keep working: `MAIL_SERVER`, `SESSION_TYPE` and
  `SQLALCHEMY_DATABASE_URI` have no reader in this repository and are consumed by the extensions.
- `pyproject.toml` declares `requires-python = ">=3.9"` and the deployment runs Python 3.9
  (`paiku.ini:3`), while `tomllib` arrived in 3.11. `docs/RELEASE_PROCESS.md:86` already records
  that the tooling needs 3.11+ while the application runs 3.9.
- `scripts/build_release.py:66` already lists `pyproject.toml` in `INCLUDE` but not in `REQUIRED`,
  so it can silently vanish from an artefact. `scripts/version.py:486-491` scans tracked `.toml`
  files for a version declaration and exempts `pyproject.toml` by name.
- `install.sh` sources `setup/make-paiku-config.sh` and `setup/make-params.sh` and then exits 1
  unconditionally, so both steps run but the script never reaches the environment or database
  initialisation. `deployment-configuration` task 8.1 repairs that flow; this change removes two
  of the steps it invokes.

### Why not `pyproject.toml`, which the user asked about

It is the obvious consolidation and it is wrong, for a reason the sibling project demonstrates.

**iqoqo reads its version out of `pyproject.toml` at runtime and its published images report
`dev-local`.** `iqoqo/app/config.py:170-175` falls back to that string when the file cannot be
read, and `iqoqo/deploy/Dockerfile` never copies `pyproject.toml` — its `COPY` lines take
`requirements.txt`, `app`, `migrations`, `scripts`, `shared`, `docs/ontology`, `run.py` and
`wsgi.py`. The chain completes: `APP_VERSION` reaches the image only as a build argument, neither
CI workflow passes `build-args`, so the Dockerfile's `ARG APP_VERSION=dev` default is what ships.

A packaging file is not a runtime dependency, and treating it as one produces a deployment whose
identity depends on a file the image was never told to include. The failure is silent and reads
as "your configuration is missing" in production. `paiku.toml` is a file the runtime layer is
required to copy, which makes the dependency explicit and gives
`scripts/build_release.py` something to verify.

Secondary, and worth less: putting `version = "..."` anywhere but `pyproject.toml` makes
`scripts/version.py`'s unmarked-declaration scan report it, so the consolidation would require
teaching that check about the new home anyway.

**Alternative considered — a Python `app/config.py` holding the defaults, with only credentials in
`.env`.** This is what iqoqo does and it is why its `.env.example` is 238 lines. A project with
forty non-credential settings becomes forty environment variables, which are compared as strings,
have no schema, and cannot hold a nested table. Rejected: the values that most need to be read
together (`DB_CONFIG`'s five fields, the scheduler's three pools) are exactly the ones a flat
environment makes hardest to keep consistent.

**Alternative considered — a YAML file**, which is the closest thing iqoqo has to a non-env
config surface (`shared/taxonomy.yaml`, `shared/permissions.yaml`, generated into Python with a
`DO NOT EDIT MANUALLY` header). That is the same generate-then-commit pattern
`scripts/version.py` already implements for the version. Rejected for now because paiku has one
config consumer rather than three generated modules, and adding a generator would be
`ai-development-setup`'s or `test-suite`'s concern. Recorded as the shape to reach if the
configuration grows a domain-data section the way iqoqo's `shared/` does.

## Goals / Non-Goals

**Goals:**

- One committed file for every non-credential setting; one gitignored file for credentials.
- A fresh checkout plus a `.env` starts the application.
- Every removed setting is removed with a recorded reason.
- `setup/db/**` receives its parameters without a shell script sourcing Python.

**Non-Goals:**

- `PUBLIC_URL` becoming authoritative, the chart URL becoming relative, forwarded-header trust
  depth, and startup validation of deployment-shape contradictions. Those are
  `deployment-configuration`'s, and its requirements describe the configuration this change
  produces. This change gives that change a surface to validate.
- The proxy, systemd, uWSGI and crontab templates, and the Python version gate. Same reason.
- Container definitions, the ordered database manifest, and schema idempotency. Those are
  `dockerize-and-migrate-deployment`'s, though task 2.8 lands here.
- Addressing historical credentials (details intentionally omitted). That is
  `purge-secrets-and-add-scanning`, ordered first.

## Decisions

### `paiku.toml` is committed and `paiku.toml` is required in the artefact

**Chosen:** a new root-level `paiku.toml`, listed in `scripts/build_release.py`'s `REQUIRED` under
a new "the configuration" group alongside `requirements.txt`.

**Reasoning:** `requirements.txt` is already required because the application cannot run without
it. The configuration file is in the same category and was not required, which is how a file
becomes optional by accident. `pyproject.toml` is `INCLUDE`d but not `REQUIRED` for the same
reason and should be added to the same group, since the release workflow builds the artefact and
a `pyproject.toml`-less artefact would fail the version tooling.

### `.env` is read directly by the application, not parsed by a new dependency

**Chosen:** `.env` is parsed by a small reader in `app/config.py`, or by `python-dotenv` if the
dependency is accepted.

**Reasoning:** the format is `KEY=value` with `#` comments and no interpolation. A parser for it
is twenty lines and has no failure modes beyond the format itself; `python-dotenv` is what iqoqo
uses and is a reasonable dependency, but a configuration system whose first act is to add a
package is a worse starting position than one that reads a file. This is reversible — swapping in
`python-dotenv` later changes one call.

The file is read but not written. `.env.example` is committed and hand-maintained, which means it
can drift; a check requires every credential the application reads to appear in it.

### Precedence is environment over committed file, and there is no third level

**Chosen:** `.env` overrides `paiku.toml`. A setting neither supplies fails at startup.

**Reasoning:** this is the order every container platform already uses (`docker compose`
`environment:` over `env_file:`), so it is the one an operator will already hold.

### Defaults live next to the consumer — reversed during verification

**Originally chosen:** `paiku.toml` declares every setting; a setting absent from it falls back
to a default declared at its consumer.

**The argument for it was sound.** A complete table of defaults in `paiku.toml` would make the
file a second copy of the application: a default that changes in the code and not in the file is
a default nobody reads, and a setting that exists in the file but is read nowhere is the dead
configuration this change is removing. So the defaults went next to the consumer instead of
into the file.

**Why it was reversed:** task 7.3 verified the scenario "a setting has no declaration" by
deleting `mail.port` from `paiku.toml`, and the application started with `MAIL_PORT` at 465.
Every one of the twenty defaults in `app/config.py` was identical to the value in
`paiku.toml`, so the fallback was not a safety net — it was a second copy, and removing a key
from the file did nothing observable. A value in two places has two answers to "what happens if
I remove this key", and the second was silent. The spec contradicted itself as a result: one
requirement said fail, the next said use the default.

Keeping the file free of defaults was right and worth keeping. Putting the *same* defaults next
to the consumer was what created the second home, because the values still had to be written
twice. So the twenty defaults are deleted: `Config` declares twenty-eight names and no values,
and `paiku.toml` is the single place a non-credential value is written.

**What this costs.** `paiku.toml` cannot be validated for completeness on its own, so the check
that catches an undeclared setting reads the code rather than the file — the same check the
version tool already runs for a second source of truth, for the same reason. And a deployment
now cannot start with a partial `paiku.toml`. It could not meaningfully do so before either:
the file is a required entry in the release artefact, so it always ships with the code.

### Startup validates, and the check is a gate rather than a warning

**Chosen:** `app/config.py` raises at import when a required setting is absent or unusable, and
`scripts/check_config.py` fails when a key is declared and unread, when a credential is in
`paiku.toml`, or when a credential is missing from `.env.example`.

**Reasoning:** iqoqo gets the fail-fast shape right and the completeness checks wrong —
`ConfigService` promises uniformity, has one call site, and its documented precedence is
contradicted in `app/utils/allegro.py:99-100`. A check that only fires in production is a check
that gets disabled; these three run in CI on every branch.

### The scheduler keys and the two inert jobs are deleted, and the deletion is recorded

**Chosen:** delete the eight `SCHEDULER_*` keys, the `@SCHEDULER.task` registrations at
`app/__init__.py:170` and `:181`, the `apscheduler` local, and the `SCHEDULER` export — and record
in `CHANGELOG.md` and `docs/RELEASE_PROCESS.md` that the scheduled ingest path does not exist and
that the crontab loop owns ingestion until `dockerize-and-migrate-deployment` §5 replaces it.

**Alternative considered — keeping the keys because `SCHEDULER_API_*` suggests an intended
feature.** Rejected: the jobs are `#TODO` stubs, one of which logs an f-string with no placeholder
and would raise `ValueError` if the scheduler were started. Keeping the keys preserves a settings
surface for a feature that has never run, and the eight keys make the real ingest path harder to
find.

### `setup/grant-rights.sh` reads `.env` and `set -a`/`envsubst` is replaced

**Chosen:** the script parses `.env` for the two values, exports them, and templates
`setup/db/mk.users.sql` and `setup/db/grant-rights.sql`.

**Alternative considered — `set -a; . ./.env; set +a`.** Rejected because sourcing `.env` executes
it, and a credential containing shell metacharacters breaks the parse. The values are read with a
parser rather than run.

**Alternative considered — leaving it to `dockerize-and-migrate-deployment`, which owns task 2.8.**
Rejected: the parameter source is being replaced here, and doing 2.8 later means writing a
container-specific mechanism for a file that no longer exists. Doing it here is the smaller
change.

### Editor configuration reads the environment

**Chosen:** replace any hardcoded development database password literal with a reference to the
`.env` value.

**Reasoning:** deleting the literal keeps the repository clean; credential hygiene and automated
scanning belong to `purge-secrets-and-add-scanning`.

## Risks / Trade-offs

- **The deployment cannot be reconfigured by a script any more** → `install.sh` currently creates
  the two files being deleted, so a first-time install has nothing to run. `.env.example` and
  `docs/RELEASE_PROCESS.md` carry the values a deployment must supply, and the migration plan
  lists them explicitly. This is the main cost of the change and it is a deliberate one: the old
  flow produced a configuration that could not be reproduced from a checkout.
- **A key with no reader is now indistinguishable from a key whose reader is in a template** →
  `scripts/check_config.py` reports keys with no reader, which is a false positive for a setting
  consumed by Flask's `from_object` convention. The check needs a declared list of
  convention-consumed keys, which is a list that must be maintained — accepted, because the
  alternative is a check that lies about its own coverage.
- **Removing the scheduler keys makes `flask_apscheduler` and its configuration surface
  unreachable** → recorded in the changelog and the release documentation as a decision with an
  owner (`dockerize-and-migrate-deployment` §5), not as dead-code cleanup.
- **Two files means a rule to remember when adding a setting** → the rule is one line, "committed
  file unless it is a credential", and it is stated in both documentation files and enforced by
  the credential check. A secret in the committed file is caught, not merely discouraged.
- **`tomli` becomes a runtime dependency on Python 3.9** → `deployment-configuration` task 8.4
  already moves the deployment off Python 3.9, which reached end of life in October 2025. Until
  then `tomli` is declared for 3.9 and the image moves to 3.11+ where `tomllib` is present.
- **The `version` line in `paiku.toml` and the version consistency check** → `paiku.toml` is added
  to `scripts/version.py`'s skip list, so a `version = "..."` line in it is not reported as a
  second source of truth. A configuration file is not a version declaration site.

## Migration Plan

1. Add `paiku.toml`, `.env.example` and `app/config.py`, and add `paiku.toml` to
   `scripts/build_release.py`'s `REQUIRED` and to `scripts/version.py`'s skip list.
2. Write `scripts/check_config.py` and confirm it fails on any committed credential literal.
3. Convert the six consumer sites to read the loaded configuration.
4. Delete the import-time CSV read and legacy dashboard constants; delete
   `TOKEN_CREATOR`, the `TODO`-bearing `SQLALCHEMY_DATABASE_URI`, `SQLALCHEMY_POOL_*` and
   `SQLALCHEMY_ENGINE_OPTIONS`.
5. Delete the `SCHEDULER_*` keys, the two job registrations and the `SCHEDULER` export; record the
   decision in `CHANGELOG.md` and `docs/RELEASE_PROCESS.md`.
6. Rewrite `setup/grant-rights.sh` to read `.env`; verify applying the database scripts twice
   succeeds and that the role password matches what the application reads.
7. Remove the hardcoded password literal from editor configuration.
8. Delete `configuration/paiku_base.py`, `configuration/params.py`, `setup/make-params.sh` and
   `setup/make-paiku-config.sh`; update `install.sh`, which sources two of them.
9. Verify a clean checkout plus a `.env` starts, and that every check passes.

**Rollback:** revert the commit. The deleted files were tracked, so `git revert` restores the
previous generator-based flow. The deployment's `config.py` and `configuration/params.py` remain
on disk untracked and are not removed by a revert, so a deployment can be returned to the old flow
by restoring them — which is why this change does not delete a working deployment's files as part
of its own step 8.

## Open Questions

None. The choice between `paiku.toml` and `pyproject.toml` is settled by iqoqo's own failure to
ship `pyproject.toml` in its runtime image; the TOML-versus-YAML question is recorded above as a
reversible choice; and whether the configuration reader uses `python-dotenv` or twenty lines of
parsing changes one call. None of the three changes the specs, the approach, or the task
breakdown.
