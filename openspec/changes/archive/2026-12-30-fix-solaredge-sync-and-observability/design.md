# Design: Fix SolarEdge V2 Sync Window, Failure Backoff, Worker Healthcheck, and OpenObserve Log Export

## Context

In production (`/opt/paiku`, running `0.19.0`), four interacting issues surfaced on 2026-12-29/30:

- SolarEdge Monitoring API V2 rejected `GET /sites/{site_id}/energy?resolution=QUARTER_HOUR` with
  HTTP 400 (`resolution=QUARTER_HOUR supports a maximum window of 12 hours`) because
  `app/ingest/solaredge.py` sent 72-hour to 168-hour windows (`MAX_QUARTER_HOUR_DAYS = 6` plus
  +/-12h padding).
- `app/resources/sql/schedule_new_syncs.sql` excluded a tenant from rescheduling today only when
  `errors IS NULL`, causing `app/worker.py` (polling every `PAIKU_WORKER_POLL_SECONDS=300`) to
  re-queue tenant 1 every ~5.5 minutes — 230 failed `task.sync` rows and 445 SolarEdge API calls
  in one day, plus 230 redundant Energa scrapes.
- `paiku-worker-1` reported `unhealthy` (`ExitCode: 127`, `pgrep: not found`) because
  `python:3.12-slim` does not ship `procps`.
- `app/observability.py` initialized OTel `TracerProvider` only (no OTLP log exporter) and failed
  to attach `SQLAlchemyInstrumentor` due to missing `greenlet`, leaving OpenObserve with traces
  only and no searchable application/worker logs.

## Goals / Non-Goals

**Goals:**

- Make `SolarEdgeV2Client.get_energy_15min()` strictly obey the `<= 12h` `QUARTER_HOUR` window
  invariant across single days, multi-day ranges, and DST transitions (23h / 24h / 25h days).
- Surface sanitized SolarEdge `4xx` error details in exception messages and logs without exposing
  tokens or secrets.
- Count OAuth token refresh calls against `service.solaredge.calls_today` and pace `app/sync.py`
  by actual HTTP calls made rather than assuming 1 call = 6 days.
- Prevent tight retry loops on failing syncs via SQL-level backoff and per-day failure caps in
  `schedule_new_syncs.sql`, while preserving immediate manual retries via
  `schedule_new_sync_for_tenant.sql`.
- Make the `worker` Docker healthcheck succeed reliably on `python:3.12-slim` without installing
  extra OS packages.
- Export structured application and worker logs via OTLP/HTTP to OpenTelemetry Collector and
  OpenObserve with `trace_id`/`span_id` correlation, and enable `SQLAlchemyInstrumentor` cleanly.
- Drive every fix via TDD (failing tests written first, then minimal implementation).

**Non-Goals:**

- Changing PostgreSQL schemas or adding Alembic migrations (existing `task.sync` and
  `service.solaredge` columns are sufficient).
- Redesigning `app/worker.py` away from its current supervised poll loop or introducing
  Celery/Redis.
- Changing the Energa scraper protocol.

## Decisions

### 1. SolarEdge V2 12-hour chunking with timezone-aware day bounds

- **Decision:** Replace `MAX_QUARTER_HOUR_DAYS = 6` with
  `MAX_QUARTER_HOUR_WINDOW = timedelta(hours=12)` in `app/ingest/solaredge.py`. Compute UTC
  start/end timestamps from the site's local timezone (defaulting to `CONFIG.TIMEZONE` /
  `Europe/Warsaw` via stdlib `zoneinfo.ZoneInfo`) for `[day 00:00 local, (end_day + 1) 00:00 local)`,
  then slice `[start_utc, end_utc)` into contiguous chunks of at most 12 hours
  (`chunk_end = min(cursor + timedelta(hours=12), end_utc)`). Merge, deduplicate by UTC `ts`, and
  sort ascending.
- **Rationale:** A standard local day requires exactly **2 calls** (`00:00–12:00`, `12:00–24:00`),
  a spring-forward 23h day requires **2 calls**, and a fall-back 25h day requires **3 calls**. This
  minimizes API credit burn compared to a blind `-12h/+36h` 72h padded window (which would take 6
  calls for 1 day).
- **Alternative considered:** Keeping `-12h/+36h` padding and slicing into six 12h chunks per day —
  rejected because it wastes 3x as many SolarEdge API calls per day.
- **Sync pacing (`app/sync.py`):** Track actual HTTP calls performed per sync (or check
  `calls_remaining = max_se_calls - se_calls_made` before each day/chunk) instead of incrementing
  `se_calls_made += 1` per multi-day batch, so `SOLAREDGE_MAX_CALLS_PER_SYNC` (default 10) cleanly
  bounds a sync to ~5 days (10 calls) per run.

### 2. Sanitized `4xx` error details and token-refresh call accounting

- **Decision:** Add a helper `_extract_error_detail(response)` in `app/ingest/solaredge.py` that
  inspects JSON `detail`, `title`, `error`, and `error_description` fields (truncated to <=160
  chars, stripped of any credential/token patterns) and appends it to `SolarEdgeError` /
  `SolarEdgeAuthError` messages. Call `self._count_call()` before `_refresh()` POSTs to the token
  endpoint so `calls_today` reflects token refreshes as well as energy fetches.
- **Rationale:** Operators immediately see why SolarEdge rejected a request
  (`SolarEdge status 400: resolution=QUARTER_HOUR supports a maximum window of 12 hours`) without
  needing ad-hoc live probes, and `calls_today` stays aligned with SolarEdge's portal counter.

### 3. SQL-level failure backoff and daily retry cap in `schedule_new_syncs.sql`

- **Decision:** Keep scheduling logic inside PostgreSQL
  (`app/resources/sql/schedule_new_syncs.sql`). Extend `cte_recent_syncs` so a non-demo tenant is
  considered recently synced (not eligible for automatic rescheduling) if ANY of the following
  hold:
  1. A sync is currently queued or running (`finished_at IS NULL`), OR
  2. A sync succeeded today (`finished_at::date = CURRENT_TIMESTAMP::date AND errors IS NULL`), OR
  3. The tenant failed within the backoff cooldown window
     (`finished_at > CURRENT_TIMESTAMP - INTERVAL '60 minutes'` after a failed run), OR
  4. The tenant already reached the automatic daily failure cap
     (`COUNT(*) FILTER (WHERE finished_at::date = CURRENT_TIMESTAMP::date AND errors IS NOT NULL) >= 4`).
- **Rationale:** PostgreSQL already owns sync scheduling (`schedule_new_syncs.sql`). Enforcing a
  60-minute cooldown + max 4 failed automatic attempts per day bounds worst-case daily failures
  from ~230 down to **4** (<= 8–12 API calls/day), while still recovering automatically from brief
  upstream outages. Manual triggers (`schedule_new_sync_for_tenant.sql`) remain unaffected so
  operators can retry immediately.
- **Alternative considered:** Adding a `next_retry_at` column via Alembic migration — rejected as
  unnecessary schema complexity when `task.sync` already records `finished_at` and `errors`.

### 4. Stdlib Python `/proc` healthcheck for `worker`

- **Decision:** Replace `pgrep -f app.worker >/dev/null` in `docker-compose.yml` and
  `docker-compose.prebuilt.yml` with a stdlib Python `/proc` check:

```sh
python -c "import pathlib, sys; sys.exit(0 if any('app.worker' in p.read_text(errors='ignore') for p in pathlib.Path('/proc').glob('[0-9]*/cmdline')) else 1)"
```

- **Rationale:** Works out of the box on `python:3.12-slim` with zero extra apt packages
  (`procps`), preserving the Docker image size budget (`deploy/image-size-budget.txt`).

### 5. OTLP/HTTP log exporting and `greenlet` dependency

- **Decision:**
  - In `app/observability.py`, when OTLP exporting is active (`OTEL_TRACES_EXPORTER=otlp`), also
    initialize `LoggerProvider(resource=resource)` with
    `BatchLogRecordProcessor(OTLPLogExporter(endpoint=f'{endpoint}/v1/logs'))` and attach
    `opentelemetry.sdk._logs.LoggingHandler(level=logging.INFO, logger_provider=log_provider)` to
    the root logger (guarded idempotently by `_INITIALIZED` and respecting
    `OTEL_LOGS_EXPORTER=none` if explicitly disabled).
  - Add `greenlet>=3.1.0` to `requirements.txt` so
    `SQLAlchemyInstrumentor().instrument(engine=DB.engine)` succeeds without logging the missing
    `greenlet` warning.
  - Keep `deploy/otel-collector-local.yaml` and `deploy/otel-collector-prod.yaml` `logs` pipelines
    wired to `otlphttp/openobserve` (already declared) and verify OpenObserve receives logs in the
    `default` `logs` stream queryable by `query_openobserve.py errors` and
    `query_openobserve.py trace`.
- **Rationale:** `opentelemetry-exporter-otlp-proto-http` is already installed in
  `requirements.txt` and includes `OTLPLogExporter`; no new external log-shipper sidecar (Fluent
  Bit / Vector) is needed for application and worker logs.

## Risks / Trade-offs

- **SolarEdge call count per day doubles from 1 to 2 for normal daily syncs** → With 12h max
  windows, 2 calls/day is the mathematical minimum for a 24h day. Default
  `SOLAREDGE_DAILY_CALL_CAP = 300` and `SOLAREDGE_MAX_CALLS_PER_SYNC = 10` easily accommodate 2
  calls/day (150 days of budget per day).
- **DST fall-back day (25h) needs 3 calls** → Handled cleanly by iterating `cursor < end_utc` in
  `<= 12h` steps rather than hardcoding 2 slices.
- **OTLP `LoggingHandler` recursion risk** → Ensure `opentelemetry` / `urllib3` exporter loggers do
  not feedback-loop into OTLP log export (set log level or filter exporter internal logs if
  needed).
- **`greenlet` adds a small binary wheel to the Docker image** → Verify `make validate-image-size`
  stays well within `deploy/image-size-budget.txt`.

## Migration Plan

1. Implement fixes following TDD tasks on the dev machine and run `make lint-all`,
   `make secret-scan`, and `make test`.
2. Build and deploy updated `paiku` image and updated `docker-compose.prebuilt.yml` to
   `/opt/paiku`.
3. Trigger a manual sync (`paiku sync`) to catch up missing days (`2026-12-28` onward), confirm
   `pv.solaredge` advances, confirm `paiku-worker-1` becomes `(healthy)`, and verify both `traces`
   and `logs` streams appear in OpenObserve via `query_openobserve.py streams`.
4. **Rollback:** Re-deploy previous image tag (`0.19.1` / `0.19.0`); no DB schema rollback is
   needed because no migrations were added.
