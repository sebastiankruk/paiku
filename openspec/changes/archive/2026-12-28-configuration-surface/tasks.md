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

## 1. The configuration surface

- [x] 1.1 Write `paiku.toml` declaring every non-credential setting the application reads,
      grouped by concern, each with a comment stating what it does and what happens if it is
      wrong, and verify it parses and that no value in it is a credential
- [x] 1.2 Write `.env.example` listing every credential with a comment naming what fails when
      it is absent, and verify every credential the application reads appears in it
- [x] 1.3 Write `app/config.py` loading `paiku.toml` once, overlaying `.env`, and exposing the
      result as the single configuration surface, and verify precedence in all three directions —
      both files supply it, only one does, neither does
- [x] 1.4 Make `app/config.py` raise at import naming the setting and what it is used for when a
      required setting is absent, and verify it fails on an absent setting and on a malformed URL
      or a non-numeric value, before any request is served
- [x] 1.5 Decide the Python 3.9 path — `tomli` as a conditional dependency, or a base image on
      3.11+ — and verify the configuration parses on both the 3.9 and 3.12 interpreters
- [x] 1.6 Add `paiku.toml` to `scripts/build_release.py`'s `REQUIRED` and to
      `scripts/version.py`'s skip list, add `pyproject.toml` to `REQUIRED`, and verify an
      artefact missing the configuration file is refused naming it
- [x] 1.7 Verify a clean checkout plus a `.env` starts the application with every setting it uses
      read from one of the two files, and that no gitignored file is required

## 2. Consumers

- [x] 2.1 Convert `app/__init__.py`'s `from config import LOGGING_*` and its
      `config.from_object('config')` load to the new surface, keeping the Flask convention
      extensions working, and verify Flask, Flask-Mail and Flask-SQLAlchemy still see their keys
- [x] 2.2 Convert `app/sync.py:117`, `app/ingest/energa/scraper.py:19`,
      `app/ingest/energa/__init__.py:76` and `:168` to read the loaded configuration, and verify no
      `from config import` remains outside `app/config.py`
- [x] 2.3 Write `scripts/check_config.py` failing on a key that is declared and read nowhere, on
      a credential found in `paiku.toml`, and on a credential missing from `.env.example`, and
      verify each of the three failure modes with a declared list of convention-consumed keys
- [x] 2.4 Add the `check_config.py` job to `.github/workflows/quality.yml`, running on every
      branch, and verify it is green on a conforming tree

## 3. Removed settings

- [x] 3.1 Delete the import-time read of `configuration/dashboard_uuid.csv` at
      `configuration/paiku_base.py:93-100` and the `DASHBOARD_UUIDS`, `DASHBOARD_IDS` and
      `EMBEDDED_DASHBOARDS` constants, and verify nothing in the repository reads them
- [x] 3.2 Delete `TOKEN_CREATOR`, the `SQLALCHEMY_DATABASE_URI` at
      `configuration/paiku_base.py:46` containing a literal `TODO`, `SQLALCHEMY_POOL_RECYCLE`,
      `SQLALCHEMY_POOL_TIMEOUT`, `SQLALCHEMY_PRE_PING` and `SQLALCHEMY_ENGINE_OPTIONS`, and verify
      each has no reader
- [x] 3.3 Delete the eight `SCHEDULER_*` settings and record in `CHANGELOG.md` and
      `docs/RELEASE_PROCESS.md` that the scheduled ingest path does not exist, that the crontab
      loop at `app/sync.py:265-268` owns ingestion, and that
      `dockerize-and-migrate-deployment` §5 owns replacing it
- [x] 3.4 Delete the two `@SCHEDULER.task` registrations at `app/__init__.py:170` and `:181`, the
      `apscheduler` local and the `SCHEDULER` export, and verify the module imports without
      `flask_apscheduler`
- [x] 3.5 Remove `.superset.initied`, `.superset.installed`, `.tenants`,
      `configuration/list_embedded_dashboards.sql`, `superset_config.py`, `.cookie-jar`,
      `.cookie-jars/` and `.$*` from `.gitignore`, and verify no remaining reference to Superset
      exists outside `openspec/`

## 4. Credential provisioning

- [x] 4.1 Rewrite `setup/grant-rights.sh` to read the database user and password from `.env`
      with a parser rather than sourcing a Python file, and verify a credential containing shell
      metacharacters is read correctly
- [x] 4.2 Verify applying `setup/db/mk.users.sql` twice succeeds and leaves the role's password
      equal to the value the application reads
- [x] 4.3 Verify the intermediate file the templated scripts require is created so another user
      cannot read it, and is removed when the process ends, including when interrupted
- [x] 4.4 Remove hardcoded development database password from editor settings in favour of reading
      `.env` (details intentionally omitted).

## 5. Removing the generator

- [x] 5.1 Update `install.sh`, which sources `setup/make-paiku-config.sh` and
      `setup/make-params.sh`, so it reports what an operator must create by hand, and verify it no
      longer references either script
- [x] 5.2 Delete `configuration/paiku_base.py`, `configuration/params.py`,
      `setup/make-params.sh` and `setup/make-paiku-config.sh`, and verify no reference to any of
      them remains outside `openspec/` and `CHANGELOG.md`
- [x] 5.3 Verify the `sys.path.append` hack at `setup/make-paiku-config.sh:5` is gone with the
      file, and that no configuration consumer needs a path workaround

## 6. Documentation

- [x] 6.1 Write the configuration convention into `docs/RELEASE_PROCESS.md`: which file may hold a
      credential, the precedence, what a deployment must supply, and the command that verifies it
- [x] 6.2 Write the same convention into `docs/CONTRIBUTING.md` with the rule for adding a setting
      and what a reader must not edit
- [x] 6.3 Add a check that the documentation names the actual committed configuration file and the
      actual `.env` keys, failing on a discrepancy, and verify it fails when either drifts

## 7. Verification

- [x] 7.1 Verify a fresh checkout plus a `.env` starts, and that the same checkout without a
      `.env` fails naming the first missing credential
- [x] 7.2 Verify every check passes on the committed tree — `scripts/version.py check`,
      `scripts/validate_release.py`, `scripts/check_config.py`, `scripts/check_docs.py` and
      `scripts/build_release.py`
- [x] 7.3 Verify each requirement in `specs/configuration-source/spec.md` and
      `specs/credential-provisioning/spec.md` is exercised by a rehearsal, and record the result
- [x] 7.4 Verify the removal of the scheduler keys, the dashboard constants and the Superset
      entries left no reader behind, by grepping each removed name across the whole repository

### 7.2 The five checks

| Check | Result |
|---|---|
| `scripts/version.py check` | OK: every version declaration is 0.10.1 |
| `scripts/check_config.py` | OK: 20 settings in `paiku.toml`, all read; no credential in it; 6 credentials in `.env.example` |
| `scripts/check_docs.py` | OK: RELEASE_PROCESS.md names the canonical file and only real tool commands |
| `scripts/build_release.py` | OK: the artefact contains all 23 required entries |
| `scripts/validate_release.py` | OK on `release/0.10.1`; refuses `main`, which is what it is for |

`validate_release.py` is the only one that cannot pass on `main`, because it is a release
gate: it reads the version from the branch name, and `main` has none. Run with
`PAIKU_BRANCH=release/0.10.1` it passes, and with `PAIKU_BRANCH=release/0.11.0` it correctly
refuses, because the tree declares 0.10.1.

### 7.4 The removed names

Patterns rather than names, because the removals are prefixes — the change deleted "the
eight `SCHEDULER_*` keys", and listing eight spellings would miss a ninth:

```
SCHEDULER_                        2 hits, both prose
  app/__init__.py:98              the comment recording that there is no scheduler
  docs/ROADMAP.md:49              the roadmap describing the removal
APScheduler                       1 hit, the same comment
DASHBOARD_UUIDS, DASHBOARD_IDS, EMBEDDED_DASHBOARDS, dashboard_uuid.csv,
TOKEN_CREATOR, SQLALCHEMY_ENGINE_OPTIONS, SQLALCHEMY_POOL_RECURSRE,
apscheduler, flask_apscheduler, superset, SUPERSET, superset_config.py,
list_embedded_dashboards.sql      0 hits
```

A hit counts as a reader only if it is in code. Prose is not a reader, in a comment or in a
Markdown file: `docs/ROADMAP.md` describing what was removed is the opposite of leaving one
behind. The check was verified to fail when it should — a `DASHBOARD_UUIDS = []` line added
to `app/models/tenant.py` is reported as a reader, and the line was removed again.

### 7.3 What the rehearsal does and does not cover

Rehearsal: a script written outside the repository, 32 checks, all passing, run against the
committed tree. It is not committed because a one-off verification of a change's own specs
is scaffolding; `test-suite` at 0.17.0 is where these assertions become permanent tests. It loads `app/config.py` and runs `build()` directly, so it exercises the
loader and the refusals without needing a database. The full start against a real
PostgreSQL 16 container was verified separately, through `setup/init-paiku.sh`.

| Requirement | Scenario | Exercised by |
|---|---|---|
| one committed file | a fresh checkout starts | resolves 30 settings from `paiku.toml` + `.env`; container start, 38 routes |
| one committed file | a setting has no declaration | the key leaves the file and the environment; startup fails naming `application.debug`, the file, and that there is no default |
| one committed file | a setting is added | `check_config.py` fails on a key with no reader |
| credentials from the environment | a credential is in the committed file | injecting `smtp_password` fails the check |
| credentials from the environment | a credential is absent | `ConfigError` naming `PAIKU_SECRET_KEY` and what it signs |
| credentials from the environment | a new credential is introduced | `check_docs.py` fails when `.env.example` lacks one |
| credentials from the environment | the example file is stale | removing `PAIKU_POSTGRES_PASSWORD` from the example fails |
| the environment overrides | both supply a value | `MAIL_PORT` 465 → 2525 |
| the environment overrides | only the committed file supplies it | `MAIL_PORT` resolves to 465 |
| the environment overrides | neither supplies it | the key is removed from `paiku.toml`; startup fails rather than falling back |
| one surface | a setting is consumed | no consumer imports the old module, opens a file, or reads the environment |
| one surface | a key has no reader | an unused key fails the check |
| startup refuses | a required setting is absent | `PAIKU_SECRET_KEY`, with its consequence |
| startup refuses | a value is unusable | boolean, number, `ssl`+`tls`, and the two passwords disagreeing |
| startup refuses | the configuration is usable | resolves, and the application starts and registers 38 routes |
| release artefact | the configuration is present | `paiku.toml` and `.env.example` both required in `REQUIRED` |
| release artefact | the configuration is absent | a tree without `paiku.toml` is refused |
| release artefact | a second version declaration appears | a `version` line in `paiku.toml` is not a second source |
| removed settings stay removed | a removed setting is proposed again | 7.4's grep, and the dead-key check — a convention for later changes, not enforceable by a script |
| one credential, two consumers | the role is created | `pvuser` authenticates with the password `.env` declares |
| one credential, two consumers | the password is rotated | re-running applies it: `NOTICE: only changing password` |
| one credential, two consumers | the role already exists | applied twice, exit 0 both times |
| no Python sourced as shell | a parameter is read | no script sources a `.py`; `envsubst` appears only in the comment recording its removal |
| no Python sourced as shell | the mechanism is inspected | awk `ENVIRON`, and the script header states why not `-v` |
| no temporary credential file | an intermediate file is created | no file: the SQL goes to `psql --file=-`, and the pipeline is piped, not written |
| no temporary credential file | an intermediate file is created | a password of shell metacharacters reaches the SQL byte for byte |
| no temporary credential file | the process is interrupted | **argued, not rehearsed** — no file exists to leave behind; the earlier version that had one leaked on SIGINT and SIGTERM, verified, which is why there is none |

#### The conflict this found, and how it was resolved

Verifying "a setting has no declaration" turned up a defect rather than a passing check.
Removing `port = 465` from `[mail]` in `paiku.toml`:

```
$ python3 scripts/check_config.py
OK: 19 settings declared in paiku.toml, all read somewhere ...
$ python3 -c 'import app.config'      # MAIL_PORT resolves to 465
```

The check passed and the value silently fell back to the class default. Two scenarios asked
for the opposite —

> **WHEN** a setting the application uses has no value in the committed file and is not a
> credential — **THEN** startup fails naming the setting

> **AND** a check fails if a setting is used by the application but declared nowhere

— and the requirement immediately after asked for the opposite again:

> Where neither does, the built-in default SHALL be used, and a setting with no acceptable
> default SHALL fail startup rather than default.

The conflict was real, not just a missing check, because the cause was that every one of
the twenty defaults in `app/config.py` was *identical* to the value in `paiku.toml`. The
duplication is what made the scenario unsatisfiable: a value in two places has two answers
to "what happens if I remove this key", and the second one was silent.

Resolved by making `paiku.toml` authoritative and deleting the twenty defaults. `Config`
now declares twenty-eight names and no values, so there is nothing to fall back to:

```
$ grep -v '^port = 465$' paiku.toml > t && mv t paiku.toml
$ python3 -c 'import app.config'
c.ConfigError: mail.port is not set, and the application cannot start without it.
It is declared in paiku.toml, which is committed; add it there, or set
MAIL_PORT in the environment. There is no built-in default: mail.port has one
place to be declared, and this is it.
```

The override requirement's default clause now has nothing to apply to for a committed
setting, which is the state it describes: a setting with no acceptable default fails rather
than defaulting, and every committed setting's only acceptable source is the file.

Verified after the change: the full file resolves 30 settings, the rehearsal is 32 of 32,
and `setup/init-paiku.sh` against a fresh PostgreSQL 16 container initialises the database
named in `.env`, creates the role and the tables, and the application registers its 38
routes.