# Design: OpenObserve and OpenTelemetry Collector

## Architecture

1. Application processes (`web`, `worker`) call `app.observability.configure_observability(app)`.
2. When `OTEL_TRACES_EXPORTER` is set to `otlp`, spans export via OTLP/HTTP to
   `http://otel-collector:4318/v1/traces` and logs emit JSON with trace correlation.
3. The OTel Collector (`deploy/otel-collector-local.yaml` in local/preview,
   `deploy/otel-collector-prod.yaml` with `postgresql` and `docker_stats` receivers in production)
   forwards traces, metrics, and logs to OpenObserve using `Basic ${env:OPENOBSERVE_BASIC_AUTH}`.
4. `scripts/ensure_env_secrets.py` auto-generates a strong OpenObserve root password meeting all
   four character-class requirements and computes `OPENOBSERVE_BASIC_AUTH`.

## Security & Verification

- All monitoring host ports bind to `127.0.0.1` only.
- `scripts/check_observability_config.py` asserts every collector YAML parses cleanly and contains
  no hardcoded passwords or auth headers.
