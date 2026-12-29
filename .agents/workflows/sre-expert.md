# Workflow: SRE Expert

1. Inspect container health (`make status`), logs, and OpenObserve telemetry (`http://127.0.0.1:5085`).
2. Run `make deploy-validate`, `make presync-check`, and `make validate-nginx`.
3. Back up PostgreSQL before destructive operations or schema migrations.
