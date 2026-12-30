<!--
Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Affero General Public License as published
by the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
-->

# Tasks: Fix SolarEdge V2 Sync Window, Failure Backoff, Worker Healthcheck, and OpenObserve Log Export

## 1. SolarEdge V2 12-Hour Chunking, Error Details & Call Accounting (TDD)

- [ ] 1.1 Write failing unit tests in `tests/test_solaredge_client.py` asserting that every `get_energy_15min()` request obeys `to - from <= 12 hours` across a standard 24h day (2 calls), a 23h DST spring-forward day (2 calls), a 25h DST fall-back day (3 calls), and a multi-day range, returning deduplicated UTC kWh samples sorted chronologically
- [ ] 1.2 Write failing unit tests in `tests/test_solaredge_client.py` asserting that HTTP 400 responses surface sanitized JSON `detail`/`title` in `SolarEdgeError` without leaking tokens or headers, and that OAuth `_refresh()` calls increment `calls_today` against `SOLAREDGE_DAILY_CALL_CAP`
- [ ] 1.3 Update `app/ingest/solaredge.py` to replace `MAX_QUARTER_HOUR_DAYS = 6` with `MAX_QUARTER_HOUR_WINDOW = timedelta(hours=12)`, slice timezone-aware local day bounds into contiguous `<= 12h` UTC chunks, merge/deduplicate/sort samples, extract sanitized `4xx` JSON `detail`/`title`, and count `_refresh()` calls via `_count_call()`
- [ ] 1.4 Update `app/sync.py` to pass the configured timezone and pace `SOLAREDGE_MAX_CALLS_PER_SYNC` by actual SolarEdge HTTP calls performed (rather than 1 call per multi-day batch), and add a unit/integration test verifying pacing stops before exceeding the per-sync call cap
- [ ] 1.5 Run `pytest tests/test_solaredge_client.py tests/test_solaredge_credentials.py` and verify all SolarEdge tests pass

## 2. Sync Scheduling Backoff & Daily Failure Cap (TDD)

- [ ] 2.1 Write failing PostgreSQL integration tests in `tests/test_sync_scheduling.py` verifying that `app/resources/sql/schedule_new_syncs.sql` (a) skips a tenant whose last failure finished `< 60 minutes` ago, (b) reschedules after the 60-minute cooldown when today's failures `< 4`, (c) stops automatic retries once a tenant has `>= 4` failed syncs today, and (d) allows manual `schedule_new_sync_for_tenant.sql` to schedule immediately when no sync is currently running
- [ ] 2.2 Update `app/resources/sql/schedule_new_syncs.sql` to enforce the 60-minute failure cooldown and 4-failures-per-day automatic cap in `cte_recent_syncs`
- [ ] 2.3 Run `pytest tests/test_sync_scheduling.py tests/test_sql_functions.py` against real PostgreSQL 18 and verify all scheduling tests pass

## 3. Worker Healthcheck Without `pgrep` (TDD)

- [ ] 3.1 Write a failing test in `tests/test_scripts.py` asserting that `worker` healthchecks in both `docker-compose.yml` and `docker-compose.prebuilt.yml` do not invoke `pgrep` and instead run a stdlib Python `/proc` check for `app.worker`
- [ ] 3.2 Update the `worker` service `healthcheck` in `docker-compose.yml` and `docker-compose.prebuilt.yml` to use a stdlib Python `/proc` check
- [ ] 3.3 Run `pytest tests/test_scripts.py` and verify compose healthcheck assertions pass

## 4. OpenObserve OTLP Log Export & SQLAlchemy Instrumentation (TDD)

- [ ] 4.1 Write failing unit tests in `tests/test_observability.py` verifying that `configure_observability(app)` (a) initializes `LoggerProvider`, `BatchLogRecordProcessor`, `OTLPLogExporter(endpoint=.../v1/logs)`, and root `LoggingHandler` when `OTEL_TRACES_EXPORTER=otlp`, (b) stays a zero-network no-op when `OTEL_TRACES_EXPORTER=none`, and (c) instruments `SQLAlchemyInstrumentor` without emitting a missing-`greenlet` warning
- [ ] 4.2 Add `greenlet>=3.1.0` to `requirements.txt` and wire OTLP/HTTP log exporting in `app/observability.py` (with recursion guard for exporter internal loggers and idempotency via `_INITIALIZED`)
- [ ] 4.3 Verify `deploy/otel-collector-local.yaml` and `deploy/otel-collector-prod.yaml` route the `logs` pipeline cleanly to `otlphttp/openobserve` and pass `make validate-observability`
- [ ] 4.4 Run `pytest tests/test_observability.py tests/test_sre_openobserve.py` and verify all observability tests pass

## 5. Full Verification, Image Size & Release Readiness

- [ ] 5.1 Run full validation suite: `make lint-all`, `make secret-scan`, `make audit-deps`, `make test`, and `make validate-openspec`
- [ ] 5.2 Build Docker images (`make docker-build`) and verify `make validate-image-size` passes within `deploy/image-size-budget.txt`
- [ ] 5.3 Update `CHANGELOG.md`, sync specs (`openspec-sync-specs`), and verify live deployment health (`/healthz`, `paiku-worker-1` `(healthy)`, `query_openobserve.py streams` showing both `traces` and `logs`, and `task.sync` succeeding for SolarEdge)
