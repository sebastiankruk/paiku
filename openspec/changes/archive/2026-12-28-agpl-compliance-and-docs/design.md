## Context

See proposal.md — Why.

The facts that shape the approach:

- `LICENSE` is the verbatim 661-line AGPL-3.0 text. It is correct and stays.
- `pyproject.toml` is 3 lines: `[tool.black]`, `line-length = 100`, `indent-size = 2`. There is no
  `[build-system]` and no `[project]` table, so paiku is currently not installable as a Python
  distribution and cannot declare a version or licence in packaging metadata.
- `package.json` is an untouched `npm init` stub: `"main": "index.js"`, `"test": "echo \"Error: no
  test specified\" && exit 1"`, `"license": "ISC"`, `"author": ""`, and repository/homepage URLs
  pointing at `sebastiankruk/pv-log`. It has no dependencies. Nothing consumes it.
- The application footer (`app/templates/_i/footer.html:4`, `app/templates/_i/common.html:13-14`)
  renders `paiku.eu 2023` and `© 2023 Paiku.eu`. `app/templates/terms_and_conditions.html:32`
  identifies the operator as "firma Paiku.eu, z siedzibą w Gdańsku".
- No `.github/` directory exists. No CI at all.
- `.context/.gitgnire` — the file is misspelled. `.context/` is therefore **not** gitignored, which
  is a separate defect owned by the `ai-development-setup` change.

The reference pattern is `iqoqo` and `cuyo-web` in this same workspace, which carry the AGPL
header on every source file, `scripts/check_license.sh` in CI, a two-tier badge cluster, and — in
cuyo-web — an executable `licence.test.ts` that exists precisely because "the licence was stated
four different ways at once and no gate noticed".

## Goals / Non-Goals

**Goals:**

- One licence statement, stated identically everywhere, with a gate that fails on disagreement.
- A section 13 compliance surface that is actually visible to a user of the deployed application.
- A README and documentation set that lets a stranger build, run, contribute to and report against
  the project.
- The first CI workflow, scoped to the two checks that concern documentation.

**Non-Goals:**

- Rotating credentials or rewriting git history (`purge-secrets-and-add-scanning`).
- Adding a lint, test, build or spec-validation pipeline. This change creates `.github/` with two
  jobs; `test-suite` adds the rest.
- Choosing the canonical version and the release process (`versioning-and-release`). The
  `[project] version` field is added here because packaging metadata cannot be valid without it,
  but the value, its source of truth and the branch-name check belong to that change.
- Rewriting the content of `terms_and_conditions.html`. Removing the false legal-entity claim and
  replacing it with a placeholder that a real operator fills in is in scope; drafting Polish legal
  text is not.

## Decisions

### Declare the licence in packaging metadata, using `-or-later`, and make the README agree

**Chosen**: SPDX `AGPL-3.0-or-later` in `pyproject.toml` and `package.json`, with `LICENSING.md`
stating in prose why, and a `license-files` entry pointing at `LICENSE`.

**Alternative considered**: `AGPL-3.0-only`, matching iqoqo's README prose.

**Rejected** because of the drift it caused there: iqoqo's README says `AGPL-3.0-only` while its
`package.json` says `AGPL-3.0-or-later`, and nothing noticed. Whichever is chosen, the check in
this change compares the *same* string in every file, so the choice itself cannot drift again.
`-or-later` is chosen because paiku has historically been self-hosted with no published grants, so
no existing recipient holds a `only` grant that would need to be honoured, and `-or-later` lets a
corporate downstream adopt it under AGPL-3.0-only if they need to.

### Make the licence an executable invariant, not a review convention

**Chosen**: `scripts/check_license.py`, run by CI, which fails if `LICENSE` is not the AGPL-3.0
text (including that section 13 `Remote Network Interaction` is present), if the SPDX identifier
differs between `pyproject.toml`, `package.json`, `LICENSING.md` and the README badge, or if a
listed source file lacks the header.

**Alternative considered**: `scripts/check_license.sh` as iqoqo does it.

**Rejected** because Python is already a hard dependency of the project and iqoqo's own shell
checker has to be paired with a pinned `shellcheck` download in CI to work at all. A Python
checker removes a tool from the critical path.

### Section 13 compliance lives in the footer, and the "source" it points at is the deployment's own repository

**Chosen**: the footer carries the four section 5(d) elements — copyright, no warranty, may be
conveyed under this licence, where to read it — plus a link labelled with the running version's
source, resolved from configuration rather than hardcoded.

**Alternative considered**: a dedicated `/license` page, and a per-deployment source URL in a
config key such as `PAIKU_SOURCE_URL`.

**Rejected for the page**: it adds a route and a navigation entry to solve a problem a footer
already solves. **Accepted for the URL**: it must be configuration, because the footer currently
hardcodes `paiku.eu` and the deployment is moving to `paiku.kruk.me` — so the URL is read from
`PUBLIC_URL`-adjacent configuration with a documented default pointing at the upstream
repository. The exact configuration key is settled by `deployment-configuration`; this change only
requires that it be configurable and that the footer not hardcode a hostname.

### Fix `package.json` rather than delete it

**Chosen**: correct it in place — SPDX identifier, description, repository, homepage, bugs URL,
author, and a `test` script that delegates to the Python test runner once that exists.

**Alternative considered**: delete it, since it has no dependencies and nothing consumes it.

**Rejected** because `git` history, the dependabot npm ecosystem entries and the GitHub linguist
language statistics all key off it, and because a deleted `package.json` on a public repository
reads as a broken checkout to anyone running `npm test`. It is corrected instead. The dead `pv-log`
repository URL is the specific defect being fixed — it sends contributors to a 404.

### Introduce CI with only the documentation gates

**Chosen**: a `quality.yml` workflow whose first two jobs are `lint-license` and `lint-markdown`,
triggered on push and pull request to `main`.

**Rationale**: the workflow has to exist before the later changes can add jobs to it, and shipping
the two checks that exist today is better than shipping an empty workflow. No test job is added
here because there are no tests; that is the `test-suite` change's job to add.

## Risks / Trade-offs

- **Adding `[project]` to `pyproject.toml` makes paiku pip-installable, which invites a packaging
  commitment (sdist contents, console entry point, dependency declaration) this change does not
  intend to honour** → the `[project]` table declares metadata and dependencies for tooling and
  licence checks; `build-system` and package discovery are left minimal, and
  `versioning-and-release` owns whether a distribution is ever published. Guard with a test that
  asserts `pip install -e .` still succeeds, so the table cannot silently become invalid.
- **`LICENSING.md` makes claims about Polish energy law and taxation** → it is scoped to
  *licensing* only. The energy-cost model belongs to `cost-and-savings-engine`, and
  `LICENSING.md` carries no claim about the accuracy of any financial figure.
- **`terms_and_conditions.html` currently names a legal entity.** Removing the name and replacing it
  with an operator-supplied value from configuration is a legal change, not a copy change →
  the value becomes a required configuration key, and the application renders an explicit
  placeholder that must be set before the terms page is considered complete.
- **Markdown lint will fail on the existing documentation** (`README.md`, `NOTES.md`, and the
  OpenSpec planning files) → lint the README and `docs/` explicitly, with a baseline allowance for
  pre-existing findings recorded in the config rather than a blanket ignore, so the count can only
  go down.

## Migration Plan

1. Land the licence checks in the same commit as the metadata corrections, so CI never observes a
   state where the check exists and the drift it detects is present.
2. `README.md` is rewritten in one commit. It carries no runtime behaviour, so a revert is a
   single `git revert`.
3. The footer and common-template changes are runtime-visible. Deploy them with the version of
   the day; reverting is a redeploy of the previous tag.
4. Documentation and community files are additive; no rollback needed.

## Open Questions

None. Every choice above is settled; none of them change the specs, the approach, or the task
breakdown.
