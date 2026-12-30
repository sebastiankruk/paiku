# log-collection Delta Specification

## ADDED Requirements

### Requirement: Application and worker logs export to OpenObserve via OTLP/HTTP

When OpenTelemetry OTLP exporting is enabled (`OTEL_TRACES_EXPORTER=otlp` and logs export is not
explicitly disabled), `app/observability.py` SHALL configure an OpenTelemetry `LoggerProvider`
with `BatchLogRecordProcessor` and `OTLPLogExporter` targeting
`<OTEL_EXPORTER_OTLP_ENDPOINT>/v1/logs`, and attach a `LoggingHandler` to the root Python logger
so structured application and worker logs are searchable in OpenObserve alongside traces with
`trace_id` and `span_id` correlation. When exporting is disabled (`none`), log exporting SHALL be
a no-op with zero network calls.

#### Scenario: OTLP mode exports structured logs alongside traces

- **WHEN** `configure_observability(app)` runs with `OTEL_TRACES_EXPORTER=otlp`
- **THEN** it initializes both OTLP trace and OTLP log exporters pointing at
  `<OTEL_EXPORTER_OTLP_ENDPOINT>/v1/traces` and `<OTEL_EXPORTER_OTLP_ENDPOINT>/v1/logs`
- **AND** attaches an OTel `LoggingHandler` to the root logger so `INFO`, `WARNING`, and `ERROR`
  records from `web` and `worker` are shipped to OpenObserve

#### Scenario: No-op mode performs no OTLP log export

- **WHEN** `configure_observability(app)` runs with `OTEL_TRACES_EXPORTER=none`
- **THEN** no OTLP trace or log exporter is created and no network connections are attempted

### Requirement: SQLAlchemy OpenTelemetry instrumentation initializes cleanly

The runtime dependency manifest (`requirements.txt`) SHALL include all packages required by
`opentelemetry-instrumentation-sqlalchemy` (including `greenlet`) so `configure_observability(app)`
instruments `DB.engine` without emitting a missing-dependency warning on container startup.

#### Scenario: SQLAlchemy instrumentation succeeds at startup

- **WHEN** `configure_observability(app)` runs in OTLP mode with dependencies from
  `requirements.txt` installed
- **THEN** `SQLAlchemyInstrumentor().instrument(engine=DB.engine)` succeeds without raising
  `ImportError` or logging a missing `greenlet` warning
