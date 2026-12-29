# Proposal — `purge-secrets-and-add-scanning` (archived, redacted)

## Why

Prior development history contained historical credentials that were removed from the active tree.
Rather than rewriting legacy history, the published repository starts from a single clean commit
with automated secret scanning enabled in CI. Specific details of the historical findings are
intentionally omitted.

## What Changes

- Removed all historical credential literals from the working tree.
- Added `.gitleaks.toml` extending the default gitleaks ruleset with no path allowlist.
- Added fail-closed `scripts/run_secret_scan.py` running pinned `gitleaks 8.30.1` over both full
  git history and the working tree.
- Wired `secret-scan` into `.github/workflows/quality.yml` with `fetch-depth: 0` and automated
  synthetic-leak regression testing in `tests/test_scripts.py`.

## Impact

- Published single-commit repository starts with zero gitleaks findings and an empty
  `.gitleaksignore`.
- Any newly committed credential fails CI immediately.
