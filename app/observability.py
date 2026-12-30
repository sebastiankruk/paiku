# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
"""OpenTelemetry & structured JSON logging setup for OpenObserve."""
import json
import logging
from datetime import UTC, datetime

_INITIALIZED = False
_LOG_HANDLER: logging.Handler | None = None
_EXPORTER_LOGGER_PREFIXES = ('opentelemetry', 'urllib3')


class _OtelLogFilter(logging.Filter):
  """Prevent OTLP exporter recursion and expose level/logger fields for OpenObserve queries."""

  def filter(self, record: logging.LogRecord) -> bool:
    name = record.name or ''
    if any(name == p or name.startswith(f'{p}.') for p in _EXPORTER_LOGGER_PREFIXES):
      return False
    if not hasattr(record, 'level'):
      record.level = record.levelname
    if not hasattr(record, 'logger'):
      record.logger = record.name
    return True


def _import_otel_logging():
  """Import OTel log APIs using the non-deprecated 1.46+ paths with 1.29–1.45 fallback."""
  try:
    from opentelemetry import logs as otel_logs
    from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
    from opentelemetry.instrumentation.logging.handler import LoggingHandler
    from opentelemetry.sdk.logs import LoggerProvider
    from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
  except ImportError:
    from opentelemetry import _logs as otel_logs
    from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
  return otel_logs, LoggerProvider, BatchLogRecordProcessor, OTLPLogExporter, LoggingHandler


class JsonLogFormatter(logging.Formatter):
  """Emit structured JSON logs with OTel trace/span correlation when present."""

  def format(self, record: logging.LogRecord) -> str:
    payload: dict[str, object] = {
      'timestamp': datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
      'level': record.levelname,
      'logger': record.name,
      'message': record.getMessage(),
    }
    trace_id = getattr(record, 'otelTraceID', None)
    span_id = getattr(record, 'otelSpanID', None)
    if trace_id and trace_id != '0':
      payload['trace_id'] = trace_id
    if span_id and span_id != '0':
      payload['span_id'] = span_id
    if record.exc_info:
      payload['exception'] = self.formatException(record.exc_info)
    return json.dumps(payload, ensure_ascii=False)


def configure_observability(app) -> bool:
  """Attach OpenTelemetry tracing/metrics/logging when enabled; no-op otherwise.

  Returns:
      bool: True if OTLP exporting was initialized, False when running in no-op mode.
  """
  global _INITIALIZED, _LOG_HANDLER

  log_format = str(app.config.get('OTEL_LOG_FORMAT', 'text')).lower()
  if log_format == 'json':
    root = logging.getLogger()
    for handler in root.handlers:
      if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
        handler.setFormatter(JsonLogFormatter())

  exporter = str(app.config.get('OTEL_TRACES_EXPORTER', 'none')).strip().lower()
  if exporter in ('', 'none', 'disabled'):
    return False

  if _INITIALIZED:
    return True

  endpoint = str(app.config.get('OTEL_EXPORTER_OTLP_ENDPOINT', 'http://otel-collector:4318')).rstrip('/')
  service_name = str(app.config.get('OTEL_SERVICE_NAME', 'paiku'))

  from opentelemetry import trace
  from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
  from opentelemetry.instrumentation.flask import FlaskInstrumentor
  from opentelemetry.instrumentation.logging import LoggingInstrumentor
  from opentelemetry.instrumentation.requests import RequestsInstrumentor
  from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
  from opentelemetry.sdk.resources import Resource
  from opentelemetry.sdk.trace import TracerProvider
  from opentelemetry.sdk.trace.export import BatchSpanProcessor

  resource = Resource.create({'service.name': service_name})
  provider = TracerProvider(resource=resource)
  provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f'{endpoint}/v1/traces')))
  trace.set_tracer_provider(provider)

  logs_exporter = str(app.config.get('OTEL_LOGS_EXPORTER') or exporter).strip().lower()
  if logs_exporter not in ('', 'none', 'disabled'):
    otel_logs, LoggerProvider, BatchLogRecordProcessor, OTLPLogExporter, LoggingHandler = (
      _import_otel_logging()
    )
    log_provider = LoggerProvider(resource=resource)
    log_provider.add_log_record_processor(
      BatchLogRecordProcessor(OTLPLogExporter(endpoint=f'{endpoint}/v1/logs'))
    )
    otel_logs.set_logger_provider(log_provider)
    log_handler = LoggingHandler(level=logging.INFO, logger_provider=log_provider)
    log_handler.addFilter(_OtelLogFilter())
    logging.getLogger().addHandler(log_handler)
    _LOG_HANDLER = log_handler

  FlaskInstrumentor().instrument_app(app, excluded_urls='/healthz,/static/.*')
  RequestsInstrumentor().instrument()
  LoggingInstrumentor().instrument(
    set_logging_format=False,
    inject_trace_context=True,
    enable_log_auto_instrumentation=False,
  )
  from app.models import DB
  try:
    with app.app_context():
      SQLAlchemyInstrumentor().instrument(engine=DB.engine)
  except ImportError as exc:
    logging.getLogger(__name__).warning('Skipping SQLAlchemy OTel instrumentation (optional dependency missing): %s', exc)

  _INITIALIZED = True
  logging.getLogger(__name__).info('OpenTelemetry initialized (service=%s, endpoint=%s)', service_name, endpoint)
  return True
