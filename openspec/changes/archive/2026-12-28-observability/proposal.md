# Observability with OpenObserve and OpenTelemetry

## Why

The legacy log-shipping pipeline was deleted in `0.11.0` after years
of drift and a broken timestamp parser. Containerized deployments now run across `web`, `worker`,
`nginx`, and `postgres` services, matching `iqoqo`'s self-hosted observability model.

## What Changes

- Replace the legacy bare-metal Vector design with **OpenObserve + OpenTelemetry Collector**
  (`docker-compose.monitoring.yml`), matching `iqoqo`.
- Instrument Flask, SQLAlchemy, `requests`, and the background worker with OpenTelemetry SDK
  (`app/observability.py`), emitting structured JSON logs with `trace_id`/`span_id` correlation.
- Keep `OTEL_TRACES_EXPORTER=none` as a zero-overhead no-op default for local unit tests.
- Provide `deploy/otel-collector-local.yaml` and `deploy/otel-collector-prod.yaml` using
  environment-variable substitution only (zero committed credentials), verified by
  `scripts/check_observability_config.py`.
- Bind OpenObserve (`5085`) and OTel Collector (`4327`/`4328`) exclusively to `127.0.0.1` so they
  never leak telemetry or collide with `iqoqo`.
