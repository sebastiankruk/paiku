# Workflow: SRE Expert

Role: `paiku-sre-expert`.

1. Query OpenObserve telemetry (`python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py health|streams|errors|trace`) and check `make validate-observability`.
2. Inspect container health (`make status`), `/healthz`, `docker stats --no-stream`, and `web`/`worker`/`nginx`/`postgres`/`otel-collector` logs.
3. Validate deployment readiness with `make deploy-validate`, `make presync-check`, `make validate-nginx`, and `docker compose exec -T web flask data verify_secrets`.
4. Inspect PostgreSQL 18 (`pg_stat_activity`, `flask db current`/`heads`) and the ingest queue (`task.sync`, non-secret `service.solaredge` quota/auth fields).
5. Always back up PostgreSQL (`paiku backup`) before any destructive operation, migration, or DDL re-application (`scripts/apply_db_ddl.py`).
6. Trace failing code paths with `scripts/codegraph.sh` and report evidence-backed root cause, safe mitigation, and verification steps.
