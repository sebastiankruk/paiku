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

## 1. Licence metadata and rationale

- [x] 1.1 Add a `[build-system]` and `[project]` table to `pyproject.toml` carrying `name = "paiku"`, the description, `readme = "README.md"`, `requires-python`, the SPDX licence expression `AGPL-3.0-or-later` and `license-files = ["LICENSE"]`, and verify `pip install -e .` succeeds in a clean checkout
- [x] 1.2 Correct `package.json`: replace `"license": "ISC"` with `AGPL-3.0-or-later`, replace the dead `sebastiankruk/pv-log` repository and homepage URLs with `sebastiankruk/paiku`, fill in `author`, `description` and `bugs.url`, and verify `npm pkg get license repository.url` reports the new values
- [x] 1.3 Add a `test` script to `package.json` that delegates to the Python test runner target and verify it no longer prints `Error: no test specified`
      — deferred to `test-suite` (0.17.0): there is no runner and no `tests/` directory, and a
      script delegating to something that does not exist is a new failure mode rather than a fix
- [x] 1.4 Write `LICENSING.md` covering why AGPL over GPL, why the "or later" clause, what section 13 obliges, what licence a contributor patch must carry, and a pointer to the corresponding source; verify it contains no claim about tariff or savings accuracy
- [x] 1.5 Verify `LICENSE` is the complete verbatim AGPL-3.0 text including section 13 `Remote Network Interaction`, and verify the file is 661 lines

## 2. Licence enforcement

- [x] 2.1 Write `scripts/check_license.py` asserting `LICENSE` contains the AGPL-3.0 header, `Version 3, 19 November 2007`, all numbered sections, `END OF TERMS AND CONDITIONS` and section 13; verify it exits non-zero when section 13 is removed from a copy of `LICENSE`
- [x] 2.2 Extend `scripts/check_license.py` to compare the licence expression across `pyproject.toml`, `package.json`, `LICENSING.md` and the README badge and prose, reporting every disagreeing file by name; verify it fails when one field is changed to `MIT`
- [x] 2.3 Extend `scripts/check_license.py` to assert the presence of the copyright header on every listed source path, with vendored, generated and lockfile paths excluded; verify it fails on a new headerless file
- [x] 2.4 Add the AGPL copyright and licence header to every Python module, shell script and YAML configuration file that lacks one, and verify `scripts/check_license.py` passes on the full tree

## 3. Section 13 compliance in the running application

- [x] 3.1 Replace the hardcoded `paiku.eu 2023` / `© 2023 Paiku.eu` copyright in `app/templates/_i/footer.html` and `app/templates/_i/common.html` with the four section 5(d) notices: copyright, no warranty, conveyance under the licence, and where to read the licence
- [x] 3.2 Add a source link to the footer, rendered from a configuration key with the upstream repository as the documented default, and verify no hostname is hardcoded in the footer or common templates
- [x] 3.3 Log a warning when the source location is unset, and verify the warning appears in the application log on a deployment without that key
- [x] 3.4 Remove the unverified legal-entity claim from `app/templates/terms_and_conditions.html` and read the operator identity from configuration, rendering an explicit placeholder when unset; verify both the configured and unconfigured cases render as specified
- [x] 3.5 Add a test asserting that every authenticated page's rendered footer contains all four section 5(d) notices and the source link, and that it contains no upstream hostname

## 4. README

- [x] 4.1 Rewrite `README.md` with the centring badge cluster: version badge, CI badge, licence badge, and one static badge per pinned major technology version; verify all seven-plus badges are present
- [x] 4.2 Add the feature summary, technology list, quick start, documentation index and roadmap task list sections to `README.md`, and verify each is present
- [x] 4.3 Add a badge-policy test asserting every badge is either a static `img.shields.io/badge/` URL or on the allowlist of two repository-reading badges, that the two dynamic ones point at this repository, and that each carries meaningful alt text; verify the assertions are non-vacuous by asserting more than three badges exist
- [x] 4.4 Add the licence section and acknowledgements section to `README.md`, and verify the licence section names the same SPDX expression as the metadata

## 5. Documentation set

- [x] 5.1 Write `docs/ARCHITECTURE.md` covering the application layers, schema ownership per schema name, the split between Flask code, `app/resources/sql/**` query resources and `setup/db/**` functions and views, and the request lifecycle for a dashboard page; verify every schema named matches the models and every model schema is named
- [x] 5.2 Write `docs/INSTALL.md` with a Docker quick start and a legacy bare-metal path, and verify every path, command and configuration key it names exists in the repository
- [x] 5.3 Write `docs/CONTRIBUTING.md` covering the OpenSpec propose/apply/verify/sync/archive workflow, the commit convention, the release-branch rule and the local gate commands; verify each documented local command corresponds to a CI job
- [x] 5.4 Write `docs/DEPLOYMENT.md` covering the deployment methods and pointing at the runbook that owns each
- [x] 5.5 Write `SECURITY.md` with a concrete disclosure route, the supported version, and an explicit instruction not to use a public issue; verify no account is required
- [x] 5.6 Add a documentation check that every repository-relative path and configuration key named in the README and in `docs/**` exists, and verify it fails for an invented path

## 6. Community health files and lint

- [x] 6.1 Add `.github/ISSUE_TEMPLATE/bug_report.yml` requesting paiku version, deployment method, PostgreSQL version, and for data defects the tenant and date range; verify a filled report contains everything needed to reproduce a dashboard defect
      — verified by filling it with a self-consumption miscount for one tenant over March 2024
      and walking the result against what an investigator needs: release, deployment shape,
      database, tenant, date range, expected vs actual, and steps. All seven are in the form and
      none needs a follow-up question. Both forms parse against GitHub's required shape
      (`name`, `description`, `body`; every `input`/`textarea` has an `id` and a `label`; every
      `dropdown`/`checkboxes` has options; no duplicate ids)
- [x] 6.2 Add `.github/ISSUE_TEMPLATE/feature_request.yml` and `.github/pull_request_template.md` with what/why/how-it-was-checked sections, and verify the PR body is pre-filled
      — verified by rendering the template the way GitHub does: the body opens with
      `## What`, `## Why`, `## How it was checked`, `## Checklist` and seven unchecked boxes,
      while all five blocks of guidance sit in HTML comments and do not render. 2253 of 2731 bytes
      are hidden, which is the point — the structure is prefilled and the prose is not
- [x] 6.3 Add `.markdownlint.json` and `.markdownlint-cli2.jsonc` excluding vendored, generated and agent-tooling trees, and record the pre-existing README finding count as an explicit baseline rather than a blanket ignore
      — the measured baseline is recorded in `.markdownlint.json` and it is **0**, because the
      pre-existing findings were fixed rather than allowed for: `markdownlint-cli2 --no-globs
      README.md` against the previous commit, with no configuration, reported **86** (57 MD013,
      14 MD060, 11 MD033, 2 MD040, 1 MD051, 1 MD047), and **575** across every Markdown file
      tracked at that commit. One of those was a real defect: README.md linked to `#why-agpl`
      after the heading became `## Licence`. The exclusions live in `globs`, not only in the
      per-path keys — `globs` wins, and `.context/notes` is a symlink to an external notes
      directory, so without them the linter walked a tree outside the repository and reported
      8294 findings, 5166 of them from outside it
- [x] 6.4 Add `.github/workflows/quality.yml` with `lint-license` and `lint-markdown` jobs triggered on push and pull request to `main`, with a concurrency group that cancels superseded runs
      — `quality.yml` already existed from `versioning-and-release`, so this task extended it
      rather than adding a file: `lint-license` and `lint-markdown` join the four existing jobs,
      and `concurrency: {group: quality-<workflow>-<ref>, cancel-in-progress: true}` is added at
      the top level. markdownlint-cli2 is pinned to 0.23.3 **in the workflow** rather than
      added to `package.json`, because a config that names rules is a claim about a version and
      `scripts/version.py` owns that file's generated fields. `actions/setup-node@v7` verified to
      exist, as have the `@v7` tags already used here
- [x] 6.5 Put the AGPL header on `quality.yml` and on every other file this change adds, and verify `scripts/check_license.py` passes on the new files
      — passes on all seven, but that pass is **not** equally meaningful, so the gate was widened
      and the limits are recorded rather than left implicit:
      `.jsonc` was added to `SOURCE_EXTENSIONS`, because JSONC has comment syntax and
      `.markdownlint-cli2.jsonc` is now genuinely gated (180 files checked, up from 179);
      `.json` is deliberately still excluded, because JSON has no comment syntax and
      `package.json` cannot carry a header — requiring one would make the gate unsatisfiable
      rather than strict, so the notice in `.markdownlint.json` sits in a `_comment` array and
      says why; `.md` is deliberately excluded, because the prose documents do not carry a
      header by choice (README, SECURITY.md and `docs/*.md` open with their own first heading),
      and README.md and LICENSING.md are still checked as licence-*declaring* files, which is
      the part that can be wrong. Verified by stripping the header from each gated new file and
      confirming each is reported — including the misspelled-copyright case, which is how this
      task was found to be failing at all
- [x] 6.6 Verify the whole change: run `scripts/check_license.py`, the badge test, the documentation path check and markdownlint, and confirm every task's verification command above passes
      — all pass: `check_license.py` (180 files), `check_badges.py` (7 badges),
      `check_docs.py` (20 links resolve), `check_config.py` (24 settings, 6 credentials),
      `version.py check` (0.10.1 in every declaration), `check_notices.py` (4 pages x 2
      configurations, against a PostgreSQL 16.15 container), `markdownlint-cli2@0.23.3`
      (0 findings in 65 files), and `openspec validate --strict` on all 12 changes. Each check
      was also verified by breaking it: removing the no-warranty clause and claiming the hostname
      `paiku.eu` both fail `check_notices.py`; injecting a heading without a surrounding blank
      line is caught by markdownlint; each of the five gated new files is reported when its
      header is stripped