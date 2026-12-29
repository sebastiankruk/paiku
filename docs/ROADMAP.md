# Roadmap

What is planned, and in which version it is planned to ship. Each item is a checkbox
and names the change that delivers it, so this document and `openspec/changes/` can be
checked against each other.

This is not the changelog. [`CHANGELOG.md`](../CHANGELOG.md) records what happened;
this records what will. They are separate documents on purpose — conflating them means
one of the two is always wrong.

Check an item when its release is cut, not when its pull request merges: a merged
change that has not been released has not been delivered.

## Not yet released

Nothing beyond `0.19.0`. Milestones `0.12.0` through `0.19.0` were consolidated and delivered
together in `0.19.0` on branch `release/0.19.0` (all 13 OpenSpec changes archived with 31
validated specs promoted to `openspec/specs/`).

## 0.10.0 — versioning and release

Superseded by 0.11.0 and never tagged. Kept because the process it established is the one every
later release uses.

- [x] `versioning-and-release` — one canonical semantic version in the packaging
      metadata, generated into `version.py` and `package.json` and verified by a check
      that also refuses a second unmarked declaration; a changelog; a release gate that
      derives the expected version from the branch name; a release workflow that tags
      the triggering commit; a verified release artefact; and this roadmap.

## 0.11.0 — licence, metadata, CI, and one configuration surface

Two changes ship together, and they are together because the numbering demanded it rather than
the work. `configuration-surface` was numbered 0.13.0 and merged first, so `main` was carrying
0.13.0's work under a canonical version of 0.10.1. A release branch would then have had to be
named for a version lower than the work it released, which `scripts/validate_release.py` refuses
— the check would have failed on the one branch where passing mattered. Releasing them together
as one 0.11.0, and moving everything from 0.14.0 down one, fixes the numbering.

- [x] `agpl-compliance-and-docs` — released in 0.11.0 — the licence declared once and made to agree across
      `LICENSE`, `pyproject.toml` and `package.json`; the dead `pv-log` repository
      identity corrected to `sebastiankruk/paiku`; the copyright holder's name corrected
      in the 190 places it appeared misspelled; licence headers checked in CI; every
      vendored front-end bundle given the notice its own licence requires, which two of them
      were not carrying at all; `app/static/THIRD-PARTY.md` as the inventory that records it;
      and the quality workflow this roadmap's later changes add their jobs to.
- [x] `configuration-surface` (was numbered 0.13.0) — released in 0.11.0 — one committed
      file declaring every setting
      that is not a credential, credentials from `.env` and nowhere else, and `app/config.py`
      refusing to start on a missing or contradictory value; `configuration/` and the two shell
      scripts that generated it deleted; the dead Superset dashboard settings, the placeholder
      secrets, the `TODO`-bearing database URI and the eight inert `SCHEDULER_*` settings
      removed; the database role created from `.env` instead of by sourcing a Python file from
      `sh`; and the `[operator]` table that replaced the hardcoded operator identity.

## 0.12.0 — a scanning gate, and history that does not need rewriting

- [x] Partly done in 0.11.0: every credential literal is out of the tree, and the repository
      intended for publication starts from that tree as a single commit rather than from 2022 —
      so the history rewrite this change specified is unnecessary, and with it the rotation
      runbook and the re-clone. That repository is created and **private**; when it is made
      public is a separate decision, and nothing here waits on it.
- [x] `purge-secrets-and-add-scanning` (shipped in 0.19.0, including synthetic leak test 6.3).

  Two of the four came out differently than they were specified, both by measurement:

  - **`.gitleaks.toml` has no allowlist.** The working tree scans to 0 findings and the history
    to 2, both historical and both fingerprinted in `.gitleaksignore`. An allowlist entry with
    nothing behind it is a path where a real credential becomes invisible, so none was written.
  - **`.gitleaksignore` is not empty.** Both findings are still reachable in `paiku-arch`; they do
    not exist in the published repository, which is one commit. So the file is what makes the scan
    green on `paiku-arch`, which is where a new finding has to fail. Specific details of the
    historical findings are intentionally omitted.

  The wrapper runs two scans, because they catch different mistakes: a secret committed once and
  deleted in the next commit is in the history and not in the tree, and a secret not committed yet
  is in neither. It fails closed three ways — no scanner, wrong scanner version, or a finding —
  because a scan that cannot run and exits 0 is a green build nobody looks at again.

  What the scan cannot do is worth stating: it finds *shaped* secrets, and not a short
  low-entropy password that resembles a word. Checking `bg-sunflowers.jpg`, the one asset with no
  recorded provenance, is not something any of this does.

No credential rotation is outstanding. Each historical finding is inactive, expired, or removed
along with the component that read it, and no active deployment depends on them. See `SECURITY.md`
for the policy summary.

That is the honest position, and it is weaker than "rotated": a token nobody can revoke is a
token whose validity is unknown rather than a token known to be dead. What makes it low risk
is that nothing reads it — the configuration file that carried it is deleted, and the
destination service is not in use. If the account becomes accessible again, destroy the token
then; until then there is nothing to do.

## 0.13.0 — logs somewhere searchable

- [x] `observability` (shipped in 0.19.0) — OpenObserve + OpenTelemetry Collector stack
      (`docker-compose.monitoring.yml`), structured JSON logging (`app/observability.py`),
      and `scripts/check_observability_config.py`.

## 0.14.0 — one set of agent instructions

- [x] `ai-development-setup` (shipped in 0.19.0) — `.agents/` holding rules, skills and
      workflows as the single copy, 8 relative symlinks (`scripts/check_symlinks.py`),
      `AGENTS.md`, CodeGraph (`scripts/codegraph.sh`), and MemPalace (`--wing paiku`).

## 0.15.0 — deployment configuration as configuration

- [x] `deployment-configuration` (shipped in 0.19.0) — `PUBLIC_URL` drives all email
      links, configurable `TRUSTED_PROXY_HOPS` (`ProxyFix`), validated `deploy/nginx.conf`.

## 0.16.0 — containerised deployment

- [x] `dockerize-and-migrate-deployment` (shipped in 0.19.0) — multi-stage non-root
      image (`deploy/Dockerfile`, `382.9 MB < 550 MB` budget), PostgreSQL 18 Compose stacks,
      standalone `paiku-cli`, and `pvstats.dump` zero-data-loss upgrade verification.

## 0.17.0 — a test suite that needs no hand-generated config

- [x] `test-suite` (shipped in 0.19.0) — real PostgreSQL 18 pytest suite (`74` tests),
      script tests (`5`), Vitest 5.1.2 JS tests (`4`), Playwright E2E (`2`), and expanded CI.

## 0.18.0 — tenant isolation and the dashboard's cost

- [x] `security-hardening` (shipped in 0.19.0) — mandatory session `tenant_id` scoping,
      404 cross-tenant isolation, `Flask-WTF` CSRF + `POST`-only destructive routes,
      `Flask-Limiter` auth rate limits, demo password bypass removed, encrypted non-echoing
      credentials, and automated security tests.
- [x] `dashboard-performance` (shipped in 0.19.0) — 9 composite `tenant_id`-leading
      indexes (`f1c2e3d4a5b6`), zero-SQL `render()`, sargable SQL predicates, adaptive
      chart granularity, and latency budget tests.

## 0.19.0 — what the energy actually cost

- [x] `cost-and-savings-engine` (shipped in 0.19.0) — migration `b2c3d4e5f6a7`,
      `costs/tariffs_seed.json`, `app/costs_engine.py`, `/dashboard/gain`,
      `/charts/cumulative_savings`, JSON export, `docs/SAVINGS.md`, and tests.
- [x] `migrate-solaredge-api-v2` (shipped in 0.19.0) — service-level OAuth credentials
      plus optional per-tenant Fleet Access API key mode.

## Dependencies

These are the orderings this roadmap is committed to. A change that needs something
from another one cannot be released before it.

| Must come first | Because |
| --- | --- |
| `agpl-compliance-and-docs` | It creates the quality workflow every later change adds a job to, and the `[project]` table whose version is canonical. |
| `purge-secrets-and-add-scanning` → `ai-development-setup` | The purge fixes `.context/.gitignore` and adds the gitleaks allowlist the vendored agent content needs, so vendoring it first re-introduces the findings. |
| `test-suite` → `security-hardening` | Tenant isolation is asserted by tests; there is no way to prove a predicate is mandatory without a harness that tries to omit it. |
| `test-suite` → `dashboard-performance` | The performance budget is a test. |
| `security-hardening` → `cost-and-savings-engine` | Money figures readable and writable across tenants is exactly the risk that capability carries. |
| `dashboard-performance` → `cost-and-savings-engine` | The calculation aggregates over the daily energy series the dashboard change produces, and depends on its validity-predicate fix. |
| `deployment-configuration` → `dockerize-and-migrate-deployment` | The image and the compose topology replace the artefacts the configuration change corrects. |
| `purge-secrets-and-add-scanning` → `configuration-surface` | The purge rotates the credentials the configuration surface reads, so a configuration change written first would be rewritten by the history sweep. |
| `configuration-surface` → `observability` | The log store's own credentials need the `.env` surface, and the collector is configured alongside the rest of the deployment. |
| `configuration-surface` → `dockerize-and-migrate-deployment` | The container's task 2.8 — replacing the script that sources a Python file to read a parameter — is done by the configuration change, because the parameter source is what it replaces. |

Two couplings between proposals are **not** in that table, because making them ordering
constraints creates a cycle, and a roadmap that asserts a cycle is a roadmap nobody can
plan against:

- `deployment-configuration` uses the trusted-hop-count mechanism that
  `security-hardening` introduces. The mechanism lands in `0.18.0`; the configuration
  change can be built before it and merged after it, but its *cookie and proxy*
  behaviour is not finished until it does.
- `test-suite` wants the throwaway-database orchestration that
  `dockerize-and-migrate-deployment` provides. The suite can be written against a local
  PostgreSQL first; making the container the required target would order the suite after
  the image, which in turn sits after the deployment configuration.

Both are recorded in the changes' own proposals. If either turns out to be a hard
constraint in practice, the fix is to edit this table and the affected versions
together, deliberately — not to let the order drift.
