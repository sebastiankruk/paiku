# Workflow: PR Finalization

Role: `paiku-release-shipper`.

1. Run `make lint-all`, `make secret-scan`, `make audit-deps`, `make test`, `make validate-nginx`, `make build-cli-package`.
2. Update `CHANGELOG.md` and `docs/ROADMAP.md` for release branches and run `python scripts/validate_release.py`.
3. Run `make knowledge-sync` (never automatic full MemPalace mining).
4. Push branch and open PR with verification evidence.
