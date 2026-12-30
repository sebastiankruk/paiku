# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html),
with the pre-1.0 convention stated in [docs/RELEASE_PROCESS.md](docs/RELEASE_PROCESS.md):
before `1.0.0`, a **minor** increment carries breaking changes and a **patch**
increment does not.

**Releases before `0.10.0` are not recorded.** The project's history reaches back
through 144 merged pull requests with no changelog, and this entry does not
reconstruct them: writing a summary from commit subjects would be guesswork about
intent, and a changelog that guesses is worse than an absent one. `0.10.0` is the
first release cut under the process this entry establishes.

## [0.19.2] - 2026-12-30

### Added

- **OTLP/HTTP log export to OpenObserve:** wired `LoggerProvider`, `BatchLogRecordProcessor`,
  `OTLPLogExporter` (`/v1/logs`), and a filtered root `LoggingHandler` in `app/observability.py`
  (with exporter recursion guard, `level`/`logger` attributes, trace correlation, optional
  `OTEL_LOGS_EXPORTER=none` override, and OTel 1.46+ public API with legacy fallback) so web and
  worker logs flow into OpenObserve alongside traces.
- **SRE & DevOps incident-analysis skill (`paiku-sre-expert`):** added canonical skill
  `.agents/skills/paiku-sre-expert/SKILL.md` (exposed across all symlinked agent tool
  directories) covering OpenObserve/OpenTelemetry triage, Docker Compose & nginx health,
  deployment contract & `flask data verify_secrets` checks, PostgreSQL 18 diagnostics, and
  background worker/SolarEdge V2/Energa ingest troubleshooting.
- **Read-only OpenObserve diagnostic CLI:** added stdlib-only
  `.agents/skills/paiku-sre-expert/scripts/query_openobserve.py` (`health`, `streams`, `search`,
  `errors`, `trace`) with read-only `SELECT` enforcement and secret-safe `.env` loading, plus
  unit tests in `tests/test_sre_openobserve.py`.

### Changed

- **SRE workflow & persona index:** bound `.agents/workflows/sre-expert.md` to
  `paiku-sre-expert` and registered `SRE & DevOps` in `.gemini/gems/index.md`.

### Fixed

- **SolarEdge V2 12-hour `QUARTER_HOUR` chunking & call accounting:** replaced
  `MAX_QUARTER_HOUR_DAYS = 6` in `app/ingest/solaredge.py` with `MAX_QUARTER_HOUR_WINDOW = 12h`,
  slicing timezone-aware local days (including 23h/24h/25h DST days) into contiguous `<= 12h` UTC
  chunks, deduplicating and sorting samples, surfacing sanitized/redacted `4xx` JSON
  `detail`/`title`, counting OAuth token refreshes against `calls_today`, and pacing
  `SOLAREDGE_MAX_CALLS_PER_SYNC` in `app/sync.py` by actual HTTP calls performed.
- **Sync scheduling failure backoff & daily retry cap:** updated
  `app/resources/sql/schedule_new_syncs.sql` to enforce a 60-minute cooldown after failed syncs and
  a cap of 4 automatic failures per tenant per day while keeping `cte_last_good_sync` scoped to
  successful runs and leaving manual `schedule_new_sync_for_tenant.sql` retries immediate.
- **Worker healthcheck without `pgrep`:** replaced `pgrep -f app.worker` in `docker-compose.yml`
  and `docker-compose.prebuilt.yml` with a stdlib Python `/proc` cmdline check that works in
  `python:3.12-slim` without `procps` and excludes its own PID.
- **Clean SQLAlchemy OTel instrumentation:** added `greenlet>=3.1.0` to `requirements.txt` so
  `SQLAlchemyInstrumentor` initializes without missing-dependency warnings.
- **`Makefile` Python 3.12 fallback:** updated `PYTHON` resolution in `Makefile` to prefer
  `python3.12` before falling back to system `python3` when `.venv` is absent, avoiding
  `ModuleNotFoundError: No module named 'tomllib'` on hosts where `python3` is Python 3.10.

## [0.19.1] - 2026-12-29

### Fixed

- **`paiku.pyz` template staging on `install`:** switched `stage_templates()` in
  `cli/paiku_cli/env_ops.py` from `Path.is_dir()`/`shutil.copy2()` to `importlib.resources.files()`
  so running the standalone `.pyz` zipapp properly extracts `docker-compose.prebuilt.yml`,
  `docker-compose.monitoring.yml`, `docker-compose.yml`, `paiku.toml`, `.env.example`,
  `deploy/nginx.conf`, and `deploy/otel-collector-local.yaml` without overwriting `.env`. Added an
  end-to-end zipapp regression test in `tests/test_cli_package.py`.
- **GHCR release publishing:** updated `.github/workflows/release.yml` to use
  `docker/login-action@v4.5.2`, `docker/setup-buildx-action@v4`, and
  `docker/build-push-action@v7` with the `org.opencontainers.image.source` label.

### Changed

- **Source-free install docs:** updated `docs/INSTALL.md` and `README.md` to lead with downloading
  `paiku.pyz` and `SHA256SUMS.txt` directly from GitHub Releases (`/releases/latest/download/`),
  plus the `flask data verify_secrets` migration check.

## [0.19.0] - 2026-12-28

Consolidated open-source maturity release delivering all planned milestones from `0.12.0` through
`0.19.0` (all 13 OpenSpec changes archived with 31 validated specs under `openspec/specs/`).

### Added

- **Cost and savings engine (`/dashboard/gain`)** — Added exact-decimal monetary columns
  (`amount_paid_net`, `amount_paid_gross`) to `costs.energa_bills` and regime/limit/provenance
  columns (`settlement_regime`, `feed_in_value`, `freeze_limit_kwh`, `over_limit_energy_price`,
  `over_limit_distribution_price`, `source`, `source_url`, `confidence`) to `costs.energa_tariff`
  (migration `b2c3d4e5f6a7`). Ships `costs/tariffs_seed.json` (Polish Energa G11 2021–2026 with VAT
  shield and freeze-limit provenance), idempotent `flask data load_tariffs`, set-based daily SQL
  reconstruction (`app/resources/sql/costs/modelled_savings.sql`), rewritten
  `pv.f_energy_bills_compared` (boundary split, day-apportioned fixed charges, `LEFT JOIN` on
  `tenant.power`), Babel `print_currency` filter, `/charts/cumulative_savings`, JSON export,
  divergence check, and [`docs/SAVINGS.md`](docs/SAVINGS.md). Feature-flagged via
  `[savings].enabled` in `paiku.toml`.
- **Docker Compose deployment stack & OpenObserve observability** — Added multi-stage non-root
  `deploy/Dockerfile`, `deploy/Dockerfile.nginx`, `deploy/nginx.conf`,
  `docker-compose{,.prebuilt,.e2e,.monitoring}.yml` (PostgreSQL 18 volume mounted at
  `/var/lib/postgresql`, non-colliding host ports `8085`/`5435`/`5085`/`4327`/`4328`),
  `app/observability.py` (structured JSON logging + OTel tracing with graceful optional
  `SQLAlchemyInstrumentor` guard), `app/worker.py`, `deploy/otel-collector-{local,prod}.yaml`, and
  `scripts/{apply_db_ddl,ensure_env_secrets,sync_deploy_dir,validate_deploy_dir,deploy_maintain,validate_image_size,check_observability_config}.py`.
- **Standalone stdlib-only `paiku-cli` package** — Added `cli/paiku_cli` (`paiku`,
  `paiku-installer`, `paikupresync`) with zero runtime dependencies, `scripts/build_cli_package.py`
  (wheel, sdist, zipapp `paiku.pyz`, and `SHA256SUMS.txt`), and version syncing in
  `scripts/version.py`.
- **Full automated test pyramid & expanded CI** — Added real PostgreSQL 18 pytest suite
  (`tests/conftest.py` auto-manages ephemeral `postgres:18-alpine`), Vitest 5.1.2 + jsdom 31.3.0
  frontend JS tests (`tests/frontend/`), Playwright E2E suite (`scripts/run_e2e.sh`,
  `tests/e2e/test_e2e_flows.py`), Ruff/Mypy config in `pyproject.toml`, and full job matrix in
  `.github/workflows/quality.yml`.
- **Canonical `.agents/` setup & knowledge tooling** — Consolidated rules, skills, and workflows
  under `.agents/` with 8 relative symlinks (`scripts/check_symlinks.py`), `AGENTS.md`, `Makefile`,
  CodeGraph integration (`scripts/codegraph.sh`), MemPalace strictly isolated to `--wing paiku`,
  and fast Python-based secret-redacting transcript sync (`scripts/sync_agy_memory.sh`).

### Changed

- **BREAKING:** **Flask 3.1.3 & SQLAlchemy 2.0/2.1 app factory upgrade** — Refactored
  `app/__init__.py` to `create_app()`, dropped unused `Pillow` and `pytz` (resolving all open
  dependency alerts; `pip-audit` and `npm audit` report 0 vulnerabilities), added `/healthz`,
  strict `/errors/<code>` allowlist, configurable `ProxyFix`, and Flask-Session 0.8+ `cachelib`
  support.
- **BREAKING:** **SolarEdge API v2 with service-level OAuth + optional Fleet key** — Moved OAuth
  application credentials (`PAIKU_SOLAREDGE_CLIENT_ID` / `_SECRET`) to operator-level `.env`
  configuration for one-click "Connect SolarEdge" onboarding while keeping optional per-tenant
  Fleet Access API keys (`X-API-Key`). Existing tenants require re-authentication on V2
  (migration `a5e0b7c2d9f1`).
- **BREAKING:** **Security hardening & tenant isolation** — Enforced mandatory
  `tenant_id == current_user.tenant_id` predicates (returning `404` for cross-tenant IDs),
  `POST`-only + `Flask-WTF` CSRF tokens across all 12 state-changing forms/routes, `Flask-Limiter`
  non-enumerating auth rate limits (`RATELIMIT_LOGIN`), removed demo-tenant password bypass, made
  `app/fn.py:render()` strictly zero-SQL, cached Fernet decryption per request, and built absolute
  email links from `PUBLIC_URL`.
- **Replaced landing-page hero image provenance** — Replaced `app/static/img/bg-sunflowers.jpg`
  with original artwork generated for paiku under `AGPL-3.0-or-later`, closing the last open item
  in `app/static/THIRD-PARTY.md`.
- **Composite indexes & adaptive chart granularity** — Added Alembic migration `f1c2e3d4a5b6` with
  9 `tenant_id`-leading composite indexes, converted chart SQL queries to sargable timestamp range
  bounds, and updated `pv.f_date_trunc` + `app/fn.py:granularity_for_range` (`<=7d` hour, `<=90d`
  day, `<=730d` week, `>730d` month). Removed hardcoded `0.8` deposit coefficient literals from
  `pv.f_energy` and `pv.f_energa_storage` in favor of `[savings].deposit_coef`.

### Fixed

- **`/dashboard/usage` 500 error on SQLAlchemy 2.x** — Switched `app/dashboard.py:usage()` from
  `dict(stats)` to `row._mapping` and safely handled empty/single-row results and `None` values in
  `print_kWh`.
- **`/dashboard/storage` timerange reset bug** — Fixed `apexchart.html`, `dashboard/{index,storage}.html`,
  `app/charts.py:fix_timerange`, and `paiku-datepicker.js` so explicit `dp-start`/`dp-end` bounds
  are always honored even when `dp-label` is present.
- **Inverted `tenant.power` validity joins** — Fixed `valid_from <= hour AND (valid_to IS NULL OR
  valid_to >= hour)` in `pv.f_energa_storage` and `app/resources/sql/costs/energa_bills_estimate.sql`.
- **Idempotent PostgreSQL 18 upgrades (`pvstats.dump` verified)** — Fixed `f_first`/`f_last` to use
  `CREATE OR REPLACE AGGREGATE`, fixed topological ordering in `scripts/apply_db_ddl.py`, updated
  `deploy/docker-entrypoint.sh` to run `stamp a5e0b7c2d9f1` + `upgrade head` on fresh databases,
  and fixed `scripts/build_release.py` so `app/config.py` and `costs/tariffs_seed.json` are always
  packaged.
- **Minor UI/tooling fixes** — Fixed stray spaces in `costs/tariffs.html` label IDs, fixed icon
  class typo in `sidenav_dash.html`, fixed `scripts/version.py` ignoring dynamic shell `$...`
  assignments, fixed `deploy/wait-for-postgres.sh` unused `TIMEOUT` warning, and replaced slow
  `jq -rRs` transcript redaction in `scripts/sync_agy_memory.sh` with compiled Python regexes.

## [0.11.0] - 2026-10-04

Licence, metadata and CI from `agpl-compliance-and-docs`, and one configuration surface from
`configuration-surface` — the second was written to be 0.13.0 and merged first, so it ships here.
Both are described in [docs/ROADMAP.md](docs/ROADMAP.md) under 0.11.0.

### Added

- **Licence headers on every source file, checked in CI** — `scripts/check_license.py` asserts
  `LICENSE` is the verbatim AGPL-3.0 including section 5(d) and section 13, that all four
  declarations agree on `AGPL-3.0-or-later`, and that every first-party source file carries the
  notice. New files are caught before they are committed, not only in CI afterwards.
- **A gate for the notice vendored code owes its own author** ⚠️ **Fix**: `moment.min.js` and
  `daterangepicker.css` shipped with **no licence notice at all** — no copyright, no licence
  identifier, nothing anywhere in either file. `app/static/THIRD-PARTY.md` now records every
  vendored asset with its version, licence and where its notice lives, and
  `scripts/check_third_party.py` fails when one stops matching. Moment.js 2.24.0's own builds ship
  without a notice, so its licence lived only in the package's `LICENSE` file and MIT's condition
  fell on whoever redistributed it.
- **A Markdown linter**, with a measured baseline rather than a blanket ignore: 86 findings in
  `README.md` and 575 across the repository at the previous commit, all fixed, so the recorded
  baseline is 0. One of them was real — `README.md` linked to `#why-agpl` after the heading became
  `## Licence`.
- **`app/static/`'s first-party files now carry the AGPL header.** Seven files there are paiku's
  own code that lived where a browser looks for it and were exempt from the header rule along with
  the vendored bundles. The exemption is now twelve named paths rather than a directory, so a file
  added there later cannot inherit a blank cheque.
- **Issue and pull request templates.** The bug report asks for the paiku version, the deployment
  method and the PostgreSQL version, and the tenant and date range when the figures are wrong —
  each of which is the thing that differs between "cannot reproduce" and "reproduced on the second
  try".
- **One configuration surface.** Every setting that is not a credential is in `paiku.toml`; every
  credential is in `.env` and nowhere else. There are no class defaults left to fall back on, so
  removing a setting is a startup failure naming the setting rather than a silent change of
  behaviour.
- **`[operator]` configuration**, replacing a hardcoded operator identity with settings that render
  explicit placeholders when unset.

### Changed

- **The copyright holder's name was misspelled in 182 places.** Every AGPL header, plus
  `pyproject.toml`'s authors table and `package.json`. `check_license.py` compared against the
  misspelling, so the gate was satisfied by the wrong thing — found when it refused two newly
  added files that had it right. `LICENSING.md` now states the holder once, which is where a reader
  looks; `LICENSE` still names nobody, because it is the FSF's text verbatim.
- **`docs/`: `ARCHITECTURE.md`, `INSTALL.md`, `DEPLOYMENT.md`, plus `SECURITY.md`, `LICENSING.md`**
  and a rewritten `README.md`. A document that names a file or a command that no longer exists is
  worse than none, because it is believed.
- **`README.md` and `ARCHITECTURE.md` no longer describe the data sources wrongly.** Both claimed
  neither supplier has a usable API. SolarEdge is not a supplier but the inverter manufacturer, and
  it does have an API which paiku uses through `solaredge-interface`; only consumption is scraped,
  because Energa publishes none. Both also named Selenium, which is in neither `requirements.txt`
  nor the code — the scraper drives `mechanize` — and `ARCHITECTURE.md` named an
  `app/ingest/solaredge/` module that does not exist.
- **`SECURITY.md` no longer claims the vendored front-end libraries are credited when they were
  not.** `bg-sunflowers.jpg`, the landing-page background, has no recorded licence or photographer
  anywhere and is listed as unknown rather than guessed at.
- **CI**: `quality.yml` gains `lint-license`, `lint-markdown` and `third-party` jobs, all of which
  pass on any branch, and a concurrency group that cancels superseded runs per ref.
- **The Logtail pipeline is gone.** `setup/vector/` is deleted rather than re-pointed; its paiku
  parser was already dead, matching `%Y-%m-%d-%T` against a format that emits `%Y-%m-%d %H:%M:%S`.
- **Versions from 0.14.0 down move by one**, because `configuration-surface` ships here instead of
  at 0.13.0.

### Fixed

- **`setup/systemd/system/paiku.service` pointed at `.env/bin`** instead of `.venv/bin`, so the
  unit could not have started.
- **`scripts/validate_release.py` and the release workflow** no longer block a legitimate release
  when GitHub's API answers `403` for want of a permission — reported as "the API would not answer"
  rather than as a branch that is not `release/*`. A gate that fails closed for the wrong reason
  still blocks shipping, so the wrong reason has to be legible.

## [0.10.1] - 2026-10-03 (on `main`, not published)

### Fixed

- **The release workflow refused the first release it was meant to cut** ⚠️ **Fix**: it
  looked up the merge's pull request with `gh api commits/{sha}/pulls`, which needs the
  `pull-requests: read` permission, while the workflow declared only `contents: write`. The
  API answered `403 Resource not accessible by integration`, and — because the gate fails
  closed — the check read that error object as a branch that was not `release/*` and
  blocked the release of `0.10.0` from a legitimate `release/0.10.0` merge. The error was a
  permission, not a violation, and the message named a branch nobody had merged from, so the
  reader was sent to look in the wrong place. The permission is declared, and the check now
  distinguishes "the API would not answer" from "it answered, and the answer is not a release
  branch", reporting each as itself. A gate that fails closed for the wrong reason is still a
  gate that blocks shipping, which is why the wrong reason has to be legible.

## [0.10.0] - 2026-10-02

### Added

- **The version is declared once, and generated everywhere else.** `pyproject.toml`
  gained a `[project]` table whose `version` is now the only declaration in the
  repository. `version.py` and `package.json` are generated from it by
  `python scripts/version.py sync` and are marked as generated in their own headers.
  Before this release the version was wrong three ways at once: `version.py` declared
  `VERSION=0.9` — two components, so two different builds could both legitimately be
  "0.9" and there was no way to order them — `package.json` declared `1.0.0` in a file
  that was an untouched `npm init` stub, and the packaging metadata declared nothing at
  all. A version that can be three different numbers is not a version.
- **`scripts/version.py`**, the one tool that changes it: `show`, an explicit
  `X.Y.Z`, `--bump major|minor|patch`, `sync` to regenerate, and `check` to verify. A
  bump that would move the version backwards is refused with both values named, and
  the tool never runs `git add` — the old `update_version.sh` staged `version.py`
  behind the author's back, which is how a generated file ends up half-committed and
  the drift becomes invisible.
- **`scripts/version.py check` fails on a second source of truth.** It reports every
  disagreeing file at once rather than the first, and it also fails when a file that is
  neither the canonical declaration nor marked as generated declares a version, so a
  new one cannot be introduced by adding a file.
- **`CHANGELOG.md`**, in the repository root, following Keep a Changelog, newest first.
- **`scripts/changelog.py`**, which prints one version's section body verbatim for use
  as release notes and fails when the section is absent. The release body is the
  changelog section, not a summary of it.
- **`scripts/validate_release.py`**, the release gate. The branch name is the source of
  truth for what is about to ship — `release/X.Y.Z` and `hotfix/X.Y.Z` are the accepted
  forms — so a mismatch with the packaging metadata or a missing changelog section is a
  release blocker rather than a warning. It reports every disagreement together, because
  a gate that reports one problem per run turns a three-file mistake into three runs. A
  section containing only the scaffolded `### Added` / `### Changed` / `### Fixed`
  headings is refused as empty: a version that looks documented and says nothing is
  worse than one with no section at all.
- **`.github/workflows/release.yml`**, which cuts a release when a version change
  reaches `main`: it checks the merge came from a `release/*` branch, skips a version
  that already has a tag, creates the tag against the commit that triggered the run,
  and publishes the changelog section as the release body.
- **`.github/workflows/quality.yml`** with the `validate-release` job, running on
  release and hotfix branches for pushes and pull requests, plus the version-consistency
  and documentation checks. The gate is deliberately *not* a required check on ordinary
  pull requests; the workflow comment explains why, and so does
  [docs/RELEASE_PROCESS.md](docs/RELEASE_PROCESS.md).
- **`scripts/build_release.py`**, which builds the release artefact and then verifies it
  contains the application's templates, static assets, server configuration and database
  objects, failing and naming any absent file. It replaces a shell script whose tar
  command omitted `paiku.ini`, wrote into a `.build/` directory it never created, and
  used `sed -i ''`.
- **`docs/ROADMAP.md`**, mapping the ten planned changes to the versions that deliver
  them, each item a checkbox, with the dependencies between them stated. It records what
  is *planned*; this file records what *happened*, and conflating them means one of the
  two is always wrong.
- **`docs/RELEASE_PROCESS.md`** and **`docs/CONTRIBUTING.md`**, covering the branch
  model, the commands, what the gate refuses, the changelog convention and the
  pre-1.0 increment convention.

### Changed

- **The footer reports the version and the revision separately.** It used to render
  `f'{VERSION}.{BUILD}'` with `BUILD` a millisecond timestamp stamped on every commit,
  so the displayed "version" was `0.9.1757013234113` — not a version in any recognisable
  form, and different on every commit, so "which version is deployed" had no stable
  answer. `revision.py` now resolves the commit (`PAIKU_REVISION`, then
  `git rev-parse --short HEAD`, then `unknown`), the footer shows `0.10.0 (ecf7b40)`,
  and two commits that changed no version report the same version.
- **`package.json`** carries the project version and is marked generated for it; its
  licence is corrected from ISC to `AGPL-3.0-or-later`, matching `LICENSE`, and its
  repository, bugs and homepage URLs point at `sebastiankruk/paiku` instead of the
  `pv-log` repository that no longer exists.
- **A release is cut by merging a release branch.** Work lands on `release/X.Y.Z`; the
  merge into `main` is the release. A merge from an ordinary branch produces no release
  and the run finishes green having done nothing, so an ordinary merge is not
  permanently red.

### Removed

- **`update_version.sh`**, which could not run on the deployment platform: its
  `sed -i ''` is BSD syntax and fails on GNU/Linux with `sed: can't read : No such file
  or directory`, and its `gdate` fallback calls `gdate` in both branches of the
  conditional, so on a machine without GNU coreutils it fails rather than falling back
  to `date`.
- **`tools/build.sh`**, with the same BSD `sed`, a tar command that omitted
  `paiku.ini`, and a build directory it never created. Its replacement builds the
  artefact and verifies its contents instead of assuming them.