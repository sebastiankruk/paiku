# Tasks — `purge-secrets-and-add-scanning` (archived, redacted)

## Completed

- [x] Remove historical credentials from the active working tree (details intentionally omitted).
- [x] Add `.gitleaks.toml` extending default rules with no path allowlist.
- [x] Add fail-closed `scripts/run_secret_scan.py` pinning `gitleaks 8.30.1` for both history and
      working-tree scans.
- [x] Wire `secret-scan` into `.github/workflows/quality.yml` with `fetch-depth: 0`.
- [x] Add synthetic leak detection test in `tests/test_scripts.py`.
- [x] Export the public repository as a single clean root commit with an empty `.gitleaksignore`
      and verify zero gitleaks findings.
