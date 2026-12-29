## Why

paiku is intended for public release under AGPL-3.0, but the repository currently
contradicts itself in four ways a recipient can see. `package.json` declares `"license": "ISC"`
and points at `github.com/sebastiankruk/pv-log` — a repository name that no longer exists —
while `LICENSE` holds the AGPL-3.0 text. The README is a private-operator runbook with no badges,
no feature summary and no build instructions. There is no `CONTRIBUTING.md`, `SECURITY.md`,
`ARCHITECTURE.md` or issue/PR templates, so nobody can contribute or report a vulnerability
through a documented channel. And AGPL-3.0 section 13 — the one clause that distinguishes the
AGPL from the GPL — requires that users interacting with a modified version over a network are
offered the corresponding source. Paiku is exactly that: a hosted multi-tenant web application.
Nothing in the running application satisfies section 13, so the licence paiku ships under
imposes an obligation the application does not currently meet.

## What Changes

- Declare the licence once and make every declaration agree: `LICENSE` stays the verbatim AGPL-3.0
  text, `pyproject.toml` gains `[project] name/version/license/readme/requires-python`, and
  `package.json` is corrected from ISC to the same SPDX identifier.
- Fix the repository identity in metadata: `package.json` currently advertises the dead
  `pv-log` URL and an empty author. Both are corrected to `sebastiankruk/paiku`.
- Add `LICENSING.md` explaining why AGPL rather than GPL, why the chosen SPDX identifier is
  `-or-later`, what section 13 obliges, and what a contributor must submit.
- Add the section 13 "Appropriate Legal Notices" surface to the running application: a footer
  copyright and licence statement, a no-warranty statement, a statement that the work may be
  conveyed under this licence, and a link to both the licence text and the corresponding source
  for the running deployment.
- Add a short AGPL copyright and licence header to source and configuration files that lack one,
  enforced by a script so it cannot drift.
- Add a licence consistency check to CI that compares `LICENSE`, `pyproject.toml`,
  `package.json`, `LICENSING.md` and the README badge and fails on disagreement.
- Replace the README with a public-project README: status badges (release, CI, licence, and one
  per pinned technology), a feature summary, a quick start, a documentation index, a roadmap
  task list, a licence section and an acknowledgements section.
- Add the documentation set a public AGPL project is expected to carry: `docs/ARCHITECTURE.md`,
  `docs/INSTALL.md`, `docs/CONTRIBUTING.md`, `docs/SECURITY.md`, `docs/DEPLOYMENT.md`.
- Add community health files: `.github/ISSUE_TEMPLATE/` (bug report with the information needed to
  reproduce a dashboard or sync defect, feature request), `.github/pull_request_template.md`,
  `SECURITY.md` contact route.
- Add markdownlint configuration so the documentation is linted in CI, excluding the generated and
  agent-tooling trees.

### Breaking

- `package.json` `license` changes from `ISC` to the AGPL-3.0 SPDX identifier. Any downstream
  consumer that read the `ISC` declaration was reading a mistake; the correct licence has always
  been the AGPL-3.0 in `LICENSE`.

## Capabilities

### New Capabilities

- `licensing-and-compliance`: the licence the project is released under is declared once and
  stated identically in every artefact that states it, every source file carries the notice, and
  the AGPL section 13 network-interaction obligations are met by the running application and
  verifiable by a test.
- `project-documentation`: the public documentation set exists and is maintained — README with
  status badges, install and architecture guides, a contributing guide that describes the
  specification-driven workflow, a security disclosure route, and community health files.

### Modified Capabilities

None. This is the first change in the project, so `openspec/specs/` is empty and every capability
is new.

## Impact

- **Metadata**: `package.json`, `pyproject.toml` (currently contains only a `[tool.black]` block
  and no project table at all).
- **New files**: `LICENSING.md`, `SECURITY.md`, `docs/ARCHITECTURE.md`, `docs/INSTALL.md`,
  `docs/CONTRIBUTING.md`, `docs/DEPLOYMENT.md`, `.markdownlint.json`, `.markdownlint-cli2.jsonc`,
  `scripts/check_license.py`.
- **Application**: `app/templates/_i/footer.html` and `app/templates/_i/common.html` (both contain
  the hardcoded `paiku.eu 2023` / `© 2023 Paiku.eu` copyright that section 13 must cover),
  `app/templates/index.html`.
- **Repository**: `README.md` rewritten; `LICENSE` verified verbatim.
- **CI**: `.github/workflows/` does not exist yet — this change introduces it, with the licence
  check and markdown lint as its first two jobs. The remaining jobs are specified by the
  `test-suite` change.
- **Explicitly deferred**: historical development credentials (details intentionally omitted) are
  addressed by the separate `purge-secrets-and-add-scanning` change and excluded from the clean
  single-commit published repository.
