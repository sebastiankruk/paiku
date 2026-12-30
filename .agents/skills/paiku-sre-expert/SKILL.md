---
name: paiku-sre-expert
description: "SRE and DevOps incident-analysis persona for paiku using OpenObserve, OpenTelemetry, Docker Compose, PostgreSQL 18, nginx, and background worker diagnostics."
license: AGPL-3.0-or-later
---

# Skill: paiku-sre-expert

Diagnose why paiku is failing, degraded, slow, or missing data across telemetry, containers,
reverse proxy, PostgreSQL 18, configuration, and SolarEdge/Energa ingest — safely and
without exposing secrets.

## Safety & Secret-Hygiene Rules

- **Never expose secrets**: Never run `cat .env`, `printenv`, `env`, or echo
  `PAIKU_SECRET_KEY`, `PAIKU_SECURITY_PASSWORD_SALT`, `PAIKU_POSTGRES_PASSWORD`,
  `PAIKU_DB_URL`, `OPENOBSERVE_ROOT_PASSWORD`, `OPENOBSERVE_BASIC_AUTH`, or decrypted
  tenant credentials (`service.energa`, `service.solaredge`).
- **Back up before any destructive DB or schema operation**:
  `paiku backup -o paiku-backup.dump` (or `pg_dump -Fc` from the `postgres` container).
- **Read-only first**: Complete evidence gathering before restarting services, editing
  configs, or running recalculation/migration commands.
- **No drive-by config drift**: Non-credentials belong in `paiku.toml`; credentials belong
  in `.env` (`mode 0600`). Keep `app/config.py` as the sole application config reader.

## Runtime Topology & Default Loopback Ports

```text
TLS Proxy -> nginx (:8085 -> :80) -> web (Gunicorn :5000, /healthz) -> postgres (PG 18 :5435 -> :5432)
                                          |
                                          +-> otel-collector (:4327 gRPC / :4328 HTTP) -> openobserve (:5085 -> :5080)
worker (python -m app.worker) ------------+
```

- Local source stack: `docker-compose.yml` (`OTEL_TRACES_EXPORTER` defaults to `none`).
- Prebuilt / preview / prod stack: `docker-compose.prebuilt.yml` (`OTEL_TRACES_EXPORTER`
  defaults to `otlp`).
- Monitoring stack: `docker-compose.monitoring.yml` (`openobserve/openobserve:v0.91.5`,
  `otel/opentelemetry-collector-contrib:0.157.0`), configured by
  `deploy/otel-collector-local.yaml` (OTLP only) or `deploy/otel-collector-prod.yaml`
  (OTLP + `postgresql` + `docker_stats`).

## Triage Runbook (Follow in Order)

### 1. OpenObserve & OpenTelemetry Analysis

Use the bundled read-only helper (reads OpenObserve Basic Auth from environment or
`--env-file` without ever printing credentials):

```sh
# 1) Verify OpenObserve health (no auth required)
python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py health

# 2) Discover active log, trace, and metric streams
python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py streams

# 3) Inspect recent application errors (default last 60 minutes)
python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py errors --minutes 60

# 4) Search a specific stream with SQL or structured filters
python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py search \
  --stream default --type logs --contains "Traceback" --minutes 120

# 5) Correlate traces and JSON logs by trace_id (injected by app/observability.py:JsonLogFormatter)
python .agents/skills/paiku-sre-expert/scripts/query_openobserve.py trace --trace-id <TRACE_ID>
```

Pass `--env-file /opt/preview.paiku/.env` or `--url http://127.0.0.1:5085` when inspecting a
deployed preview/production instance (or SSH-tunneled OpenObserve).

**OpenObserve & Collector failure checks:**

- Validate collector configs: `make validate-observability` (`scripts/check_observability_config.py`).
- Check monitoring containers: `docker compose -f docker-compose.monitoring.yml ps` and
  `docker compose -f docker-compose.monitoring.yml logs --tail=150 otel-collector openobserve`.
- Collector `401 Unauthorized` against OpenObserve: `OPENOBSERVE_BASIC_AUTH` drifted from
  `OPENOBSERVE_ROOT_USER`/`OPENOBSERVE_ROOT_PASSWORD`, or the volume kept an older root
  password -> run `make ensure-secrets` then `make monitoring-reset-auth`.
- No spans arriving: confirm `OTEL_TRACES_EXPORTER=otlp` and
  `OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318`, and verify `web`/`worker` share
  the Docker network with `otel-collector`.
- Missing PostgreSQL/Docker metrics: confirm `OTEL_COLLECTOR_CONFIG` points to
  `deploy/otel-collector-prod.yaml` (local config only collects `otlp`).

### 2. Container Health, Logs & Proxy (`nginx` + `web` + `worker`)

```sh
make status                                  # or: paiku status
curl -fsS http://127.0.0.1:${WEB_PORT:-8085}/healthz
docker stats --no-stream
docker compose logs --tail=200 web worker nginx postgres
make validate-nginx                          # nginx -t against deploy/nginx.conf
```

Key checks:

- `/healthz` returns HTTP `200` `{"status":"ok","version":"...","db":"ok"}`; HTTP `503`
  with `"db":"error"` means Flask cannot execute `SELECT 1` on PostgreSQL.
- `nginx` (`deploy/nginx-main.conf`) emits JSON access logs (`status`, `request_time`,
  `request_uri`, `http_x_forwarded_for`, `http_x_forwarded_proto`). `deploy/nginx.conf`
  resolves `web:5000` via Docker DNS `127.0.0.11` and intentionally never redirects
  HTTP->HTTPS to prevent redirect loops behind Cloudflare Tunnel / TLS proxies.
- Login/CSRF loops or broken OAuth/email links: check `PUBLIC_URL` (must end with `/`),
  `TRUSTED_PROXY_HOPS` (`0` direct, `1` behind nginx or Cloudflare Tunnel), and
  `SESSION_COOKIE_SECURE` (`false` over local HTTP, `true` behind HTTPS).
- Unexpected `429 Too Many Requests`: check `Flask-Limiter` defaults in `paiku.toml`
  (`ratelimit_default = "200 per hour"`, `ratelimit_login = "10 per minute"`).

### 3. Deployment Contract, Config & Encrypted Secrets

```sh
make deploy-validate                         # checks required deploy files & .env 0600 perms
make deploy-verify                           # strict check including .env presence
make presync-check                           # or: paiku doctor --dir <DEPLOY_DIR>
python scripts/check_config.py               # verifies paiku.toml + .env.example contract
make deploy-maintain                         # inspect stale *.bak/*.tmp debris
```

Verify encrypted tenant credentials decrypt cleanly under the active
`PAIKU_SECURITY_PASSWORD_SALT` (safe read-only CLI; prints status codes only, never
secrets):

```sh
docker compose exec -T web flask data verify_secrets
```

### 4. PostgreSQL 18, Migrations & Deterministic DDL

```sh
# Alembic head alignment (must be a single linear head)
docker compose exec -T web flask db current
docker compose exec -T web flask db heads

# Active, slow, or blocked queries
docker compose exec -T postgres psql -U "${POSTGRES_USER:-pvuser}" -d "${POSTGRES_DB:-pvstats}" -c \
  "SELECT pid, state, wait_event_type, wait_event, now() - query_start AS duration, left(query, 120) AS query
   FROM pg_stat_activity WHERE datname = current_database() AND state <> 'idle' ORDER BY duration DESC;"

# Check for missing SQL functions / views (all 24 live under setup/db/)
docker compose exec -T postgres psql -U "${POSTGRES_USER:-pvuser}" -d "${POSTGRES_DB:-pvstats}" -c \
  "SELECT routine_schema, routine_name FROM information_schema.routines WHERE routine_schema IN ('public','pv') ORDER BY 1,2;"
```

If `pv.f_*` functions or views drifted or are missing (entrypoint runs this when
`PAIKU_RUN_MIGRATIONS=1` on `web`), re-apply deterministically after taking a backup:

```sh
docker compose exec -T web python scripts/apply_db_ddl.py --no-schemas
```

### 5. Background Worker & Ingest Queue (`task.sync`, SolarEdge V2, Energa)

The `worker` service runs `python -m app.worker` (poll interval
`PAIKU_WORKER_POLL_SECONDS`, default `300`s) calling `PVStatsSync.schedule_syncs()` and
`PVStatsSync.run_sync()`.

Inspect recent sync runs, stuck jobs, and SolarEdge V2 quota/auth state (non-secret columns
only):

```sh
# Recent sync queue entries and errors (look for Energa:-1, SolarEdge:-1, or finished_at IS NULL)
docker compose exec -T postgres psql -U "${POSTGRES_USER:-pvuser}" -d "${POSTGRES_DB:-pvstats}" -c \
  "SELECT id, tenant_id, initialize, start_at, finished_at, data_from, data_to, errors, update_ts
   FROM task.sync ORDER BY id DESC LIMIT 25;"

# SolarEdge V2 auth mode & daily call budget (NEVER select encrypted token/secret columns)
docker compose exec -T postgres psql -U "${POSTGRES_USER:-pvuser}" -d "${POSTGRES_DB:-pvstats}" -c \
  "SELECT tenant_id, site_id, auth_mode, token_expires_at, calls_day, calls_today
   FROM service.solaredge ORDER BY tenant_id;"
```

Common ingest failures & recovery:

- `auth_mode = 'v1_legacy'`: tenant must reconnect SolarEdge via OAuth V2 or Fleet API key.
- `calls_today >= SOLAREDGE_DAILY_CALL_CAP` (default `300`) or pacing at
  `SOLAREDGE_MAX_CALLS_PER_SYNC` (default `10`): expected quota protection; remaining days
  resume on subsequent syncs.
- `Energa:-1` or `SolarEdge:-1`: inspect `worker` container logs and OpenObserve errors for
  the exact exception; run `flask data verify_secrets` to rule out salt mismatch.
- Stale materialized charts/savings after manual DB fixes:
  `docker compose exec -T web flask data update_calculations <tenant_id> True <YYYY-MM-DD>`.
- Missing default Polish G11 tariff periods:
  `docker compose exec -T web flask data load_tariffs`.

### 6. Code Correlation & Incident Report

When telemetry points to a failing route, SQL function, or worker exception:

1. Trace the symbol and callers with `scripts/codegraph.sh query|node|callers|callees`.
2. Identify affected tests with `scripts/codegraph.sh affected <files...>`.
3. Report findings with: **Symptom & Impact**, **Timeline & Evidence** (timestamps,
   `trace_id`, HTTP statuses, log excerpts, SQL rows), **Root Cause**, **Safe Mitigation /
   Fix**, and **Verification Commands**.
