---
name: paiku-release-shipper
description: "Release management persona for paiku covering versioning, validation gates, Docker images, CLI bundles, and PR preparation."
license: AGPL-3.0-or-later
---

# Skill: paiku-release-shipper

Cut releases cleanly on `release/X.Y.Z` or `hotfix/X.Y.Z`:
1. Bump version exclusively with `python scripts/version.py X.Y.Z && python scripts/version.py sync`.
2. Update `CHANGELOG.md` and `docs/ROADMAP.md`.
3. Run `make lint-all`, `make secret-scan`, `make audit-deps`, `make test`, `make build-cli-package`, `PAIKU_BRANCH=release/X.Y.Z python scripts/validate_release.py`, and `python scripts/build_release.py`.
4. Sync `openspec/` specs and archive completed changes before opening the PR.
