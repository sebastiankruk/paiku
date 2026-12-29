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
  global _INITIALIZED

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

  FlaskInstrumentor().instrument_app(app, excluded_urls='/healthz,/static/.*')
  RequestsInstrumentor().instrument()
  LoggingInstrumentor().instrument(set_logging_format=False)
  from app.models import DB
  try:
    with app.app_context():
      SQLAlchemyInstrumentor().instrument(engine=DB.engine)
  except ImportError as exc:
    logging.getLogger(__name__).warning('Skipping SQLAlchemy OTel instrumentation (optional dependency missing): %s', exc)

  _INITIALIZED = True
  logging.getLogger(__name__).info('OpenTelemetry initialized (service=%s, endpoint=%s)', service_name, endpoint)
  return True
