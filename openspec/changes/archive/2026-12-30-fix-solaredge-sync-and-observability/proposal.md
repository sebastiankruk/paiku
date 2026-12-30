# Fix SolarEdge V2 Sync Window, Failure Backoff, Worker Healthcheck, and OpenObserve Log Export

## Why

Production telemetry on 2026-12-29/30 revealed four compounding operational defects:

1. SolarEdge Monitoring API V2 now enforces a **12-hour maximum window** for
   `resolution=QUARTER_HOUR`, causing every `get_energy_15min()` call (currently 72–168 hours) to
   fail with `HTTP 400` (`SolarEdge:-1`).
2. `schedule_new_syncs.sql` has no failure backoff or daily retry cap, so the background worker
   re-schedules failed syncs every ~5 minutes — generating 230+ failed `task.sync` rows and 445
   SolarEdge API calls in a single day (and re-scraping Energa on every retry).
3. `paiku-worker-1` is permanently `unhealthy` (`FailingStreak > 3000`) because its Docker
   healthcheck invokes `pgrep`, which is absent from `python:3.12-slim`.
4. OpenObserve currently receives OTLP traces only (zero log streams), and SQLAlchemy OTel
   instrumentation logs a missing `greenlet` warning at startup, forcing operators to fall back to
   raw `docker logs` to see failure messages.

Fixing all four together restores reliable SolarEdge ingestion, protects API call budgets, fixes
container health reporting, and closes the OpenObserve log-collection gap.

## What Changes

- **SolarEdge V2 12-hour chunking & error diagnostics:** Split `QUARTER_HOUR` energy fetches into
  contiguous `<= 12h` windows (respecting the configured site timezone and DST 23h/24h/25h days),
  deduplicate and sort returned samples, extract sanitized JSON `detail`/`title` from `4xx`
  responses into `SolarEdgeError` messages without leaking credentials, count OAuth token refresh
  calls against the daily call budget, and align `app/sync.py` per-sync call pacing with actual
  HTTP calls made.
- **Sync scheduling failure backoff:** Add a cooldown interval and per-day failure retry cap in
  `app/resources/sql/schedule_new_syncs.sql` so repeated automatic sync failures cannot spin every
  5 minutes, while keeping manual operator/user triggers (`schedule_new_sync_for_tenant.sql`) able
  to retry immediately.
- **Worker healthcheck without `pgrep`:** Replace `pgrep -f app.worker` in `docker-compose.yml` and
  `docker-compose.prebuilt.yml` with a stdlib Python `/proc` process check that works in
  `python:3.12-slim` with zero extra OS packages.
- **OTLP log export & SQLAlchemy instrumentation:** Wire OpenTelemetry OTLP/HTTP log exporting
  (`LoggerProvider` + `BatchLogRecordProcessor` + `OTLPLogExporter` + `LoggingHandler`) in
  `app/observability.py` so structured application/worker logs with `trace_id`/`span_id` flow into
  OpenObserve's `logs` stream alongside traces; install `greenlet` in `requirements.txt` so
  `SQLAlchemyInstrumentor` activates cleanly without startup warnings.
- **TDD test coverage:** Author failing unit, PostgreSQL integration, observability, and
  compose-contract tests first for every fix before implementing production changes.

## Capabilities

### New Capabilities

- (none — all changes extend existing capabilities)

### Modified Capabilities

- `solaredge-v2-integration`: Enforce `<= 12h` `QUARTER_HOUR` request windows, surface sanitized
  SolarEdge `4xx` error details, count OAuth token refreshes against the daily call budget, and
  pace multi-call per-day syncs accurately.
- `orchestrated-runtime`: Enforce automatic sync retry backoff and daily failure caps in scheduled
  background ingest, and use a container-native (non-`pgrep`) worker healthcheck.
- `log-collection`: Export structured application and worker logs via OTLP/HTTP to OpenTelemetry
  Collector and OpenObserve with trace correlation, and enable SQLAlchemy OTel instrumentation
  without missing-dependency warnings.

## Impact

- **Code:** `app/ingest/solaredge.py`, `app/sync.py`, `app/resources/sql/schedule_new_syncs.sql`,
  `app/observability.py`.
- **Deployment & Dependencies:** `docker-compose.yml`, `docker-compose.prebuilt.yml`,
  `deploy/otel-collector-local.yaml`, `deploy/otel-collector-prod.yaml`, `requirements.txt`.
- **Tests:** `tests/test_solaredge_client.py`, `tests/test_sync_scheduling.py`,
  `tests/test_observability.py`, `tests/test_scripts.py`.
- **Database Schema:** No Alembic schema migration required (reuses existing `task.sync` and
  `service.solaredge` columns).
