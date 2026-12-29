# Design — `purge-secrets-and-add-scanning` (archived, redacted)

## Context

Legacy development commits contained historical credentials (details intentionally omitted). All
have been removed from the active codebase, and none are used by active deployments.

## Decisions

### Single clean root commit for publication

**Chosen:** publish from a single parentless commit rather than rewriting legacy history in place.

**Reasoning:** removing strings from a working tree does not remove them from older commits.
Publishing from a single clean commit guarantees zero historical findings and lets
`.gitleaksignore` remain empty in the public repository.

### Fail-closed secret scanning with no path allowlist

**Chosen:** `scripts/run_secret_scan.py` invokes pinned `gitleaks 8.30.1` on both `gitleaks git`
and `gitleaks dir .`, failing closed on missing scanner, version mismatch, or any finding.
`.gitleaks.toml` extends default rules unmodified with no path allowlist.
