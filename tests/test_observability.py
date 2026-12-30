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
"""Unit tests for OTLP trace/log export and clean SQLAlchemy instrumentation."""
import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask

from app import observability as obs

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def clean_observability():
  root = logging.getLogger()
  saved_handlers = list(root.handlers)
  saved_init = obs._INITIALIZED
  saved_log_handler = getattr(obs, '_LOG_HANDLER', None)
  obs._INITIALIZED = False
  if hasattr(obs, '_LOG_HANDLER'):
    obs._LOG_HANDLER = None
  try:
    yield
  finally:
    for h in list(root.handlers):
      if h not in saved_handlers:
        root.removeHandler(h)
    obs._INITIALIZED = saved_init
    if hasattr(obs, '_LOG_HANDLER'):
      obs._LOG_HANDLER = saved_log_handler


def test_noop_mode_creates_no_exporters_or_log_handler(clean_observability):
  app = Flask(__name__)
  app.config['OTEL_TRACES_EXPORTER'] = 'none'
  app.config['OTEL_LOG_FORMAT'] = 'text'
  root = logging.getLogger()
  before = list(root.handlers)

  with patch('opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter') as span_exp, \
       patch('opentelemetry.exporter.otlp.proto.http.log_exporter.OTLPLogExporter') as log_exp:
    result = obs.configure_observability(app)

  assert result is False
  span_exp.assert_not_called()
  log_exp.assert_not_called()
  assert list(root.handlers) == before


def test_otlp_mode_initializes_log_exporter_handler_and_is_idempotent(clean_observability):
  app = Flask(__name__)
  app.config['OTEL_TRACES_EXPORTER'] = 'otlp'
  app.config['OTEL_EXPORTER_OTLP_ENDPOINT'] = 'http://otel-collector:4318/'
  app.config['OTEL_SERVICE_NAME'] = 'paiku-test'
  app.config['OTEL_LOG_FORMAT'] = 'text'
  root = logging.getLogger()
  before = set(root.handlers)

  mock_span_exp = MagicMock()
  mock_log_exp = MagicMock()
  mock_log_proc = MagicMock()
  mock_log_provider = MagicMock()
  mock_set_logger_provider = MagicMock()
  mock_flask_inst = MagicMock()
  mock_req_inst = MagicMock()
  mock_log_inst = MagicMock()
  mock_sa_inst = MagicMock()

  with patch('opentelemetry.trace.set_tracer_provider'), \
       patch('opentelemetry.sdk.trace.TracerProvider'), \
       patch('opentelemetry.sdk.trace.export.BatchSpanProcessor'), \
       patch('opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter', return_value=mock_span_exp) as span_cls, \
       patch('opentelemetry.logs.set_logger_provider', mock_set_logger_provider), \
       patch('opentelemetry.sdk.logs.LoggerProvider', return_value=mock_log_provider) as lp_cls, \
       patch('opentelemetry.sdk.logs.export.BatchLogRecordProcessor', return_value=mock_log_proc) as blp_cls, \
       patch('opentelemetry.exporter.otlp.proto.http.log_exporter.OTLPLogExporter', return_value=mock_log_exp) as le_cls, \
       patch('opentelemetry.instrumentation.flask.FlaskInstrumentor', return_value=mock_flask_inst), \
       patch('opentelemetry.instrumentation.requests.RequestsInstrumentor', return_value=mock_req_inst), \
       patch('opentelemetry.instrumentation.logging.LoggingInstrumentor', return_value=mock_log_inst), \
       patch('opentelemetry.instrumentation.sqlalchemy.SQLAlchemyInstrumentor', return_value=mock_sa_inst), \
       patch('app.models.DB', MagicMock(engine=MagicMock())):
    first = obs.configure_observability(app)
    second = obs.configure_observability(app)

  assert first is True and second is True
  span_cls.assert_called_once_with(endpoint='http://otel-collector:4318/v1/traces')
  le_cls.assert_called_once_with(endpoint='http://otel-collector:4318/v1/logs')
  blp_cls.assert_called_once_with(mock_log_exp)
  lp_cls.assert_called_once()
  assert lp_cls.call_args.kwargs['resource'].attributes['service.name'] == 'paiku-test'
  mock_log_provider.add_log_record_processor.assert_called_once_with(mock_log_proc)
  mock_set_logger_provider.assert_called_once_with(mock_log_provider)

  # LoggingInstrumentor must inject trace context without installing a duplicate unfiltered handler.
  mock_log_inst.instrument.assert_called_once_with(
    set_logging_format=False,
    inject_trace_context=True,
    enable_log_auto_instrumentation=False,
  )

  added = [h for h in root.handlers if h not in before]
  assert len(added) == 1
  otel_handler = added[0]
  assert otel_handler.level == logging.INFO

  # Verify recursion guard blocks exporter internal loggers and populates level/logger fields.
  for noisy in ('opentelemetry.sdk.logs', 'opentelemetry.exporter.otlp', 'urllib3.connectionpool'):
    rec = logging.LogRecord(noisy, logging.WARNING, __file__, 1, 'internal msg', (), None)
    assert otel_handler.filter(rec) is False

  app_rec = logging.LogRecord('app.worker', logging.ERROR, __file__, 1, 'sync failed', (), None)
  assert otel_handler.filter(app_rec)
  assert app_rec.level == 'ERROR'
  assert app_rec.logger == 'app.worker'


def test_otlp_logs_can_be_explicitly_disabled(clean_observability):
  app = Flask(__name__)
  app.config['OTEL_TRACES_EXPORTER'] = 'otlp'
  app.config['OTEL_LOGS_EXPORTER'] = 'none'
  app.config['OTEL_EXPORTER_OTLP_ENDPOINT'] = 'http://otel-collector:4318'
  root = logging.getLogger()
  before = set(root.handlers)

  with patch('opentelemetry.trace.set_tracer_provider'), \
       patch('opentelemetry.sdk.trace.TracerProvider'), \
       patch('opentelemetry.sdk.trace.export.BatchSpanProcessor'), \
       patch('opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter'), \
       patch('opentelemetry.exporter.otlp.proto.http.log_exporter.OTLPLogExporter') as le_cls, \
       patch('opentelemetry.instrumentation.flask.FlaskInstrumentor'), \
       patch('opentelemetry.instrumentation.requests.RequestsInstrumentor'), \
       patch('opentelemetry.instrumentation.logging.LoggingInstrumentor'), \
       patch('opentelemetry.instrumentation.sqlalchemy.SQLAlchemyInstrumentor'), \
       patch('app.models.DB', MagicMock(engine=MagicMock())):
    assert obs.configure_observability(app) is True

  le_cls.assert_not_called()
  assert [h for h in root.handlers if h not in before] == []


def test_sqlalchemy_instrumentor_initializes_without_greenlet_warning(clean_observability, flask_app, caplog):
  from opentelemetry.instrumentation.logging import LoggingInstrumentor
  from opentelemetry.instrumentation.requests import RequestsInstrumentor
  from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

  reqs = (REPO_ROOT / 'requirements.txt').read_text(encoding='utf-8')
  assert 'greenlet>=3.1.0' in reqs

  prev_traces = flask_app.config.get('OTEL_TRACES_EXPORTER')
  prev_logs = flask_app.config.get('OTEL_LOGS_EXPORTER')
  flask_app.config['OTEL_TRACES_EXPORTER'] = 'otlp'
  flask_app.config['OTEL_LOGS_EXPORTER'] = 'none'
  flask_app.config['OTEL_EXPORTER_OTLP_ENDPOINT'] = 'http://127.0.0.1:0'

  try:
    with caplog.at_level(logging.WARNING), \
         patch('opentelemetry.trace.set_tracer_provider'), \
         patch('opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter'), \
         patch('opentelemetry.sdk.trace.export.BatchSpanProcessor'), \
         patch('opentelemetry.instrumentation.flask.FlaskInstrumentor'):
      assert obs.configure_observability(flask_app) is True
  finally:
    flask_app.config['OTEL_TRACES_EXPORTER'] = prev_traces
    flask_app.config['OTEL_LOGS_EXPORTER'] = prev_logs
    for inst in (SQLAlchemyInstrumentor(), LoggingInstrumentor(), RequestsInstrumentor()):
      try:
        inst.uninstrument()
      except Exception:
        pass

  warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
  assert not any('greenlet' in m.lower() or 'skipping sqlalchemy' in m.lower() for m in warnings), warnings


def test_json_log_formatter_includes_trace_and_span_ids():
  fmt = obs.JsonLogFormatter()
  rec = logging.LogRecord('app.worker', logging.INFO, __file__, 10, 'hello world', (), None)
  rec.otelTraceID = 'a' * 32
  rec.otelSpanID = 'b' * 16
  parsed = json.loads(fmt.format(rec))
  assert parsed['level'] == 'INFO'
  assert parsed['logger'] == 'app.worker'
  assert parsed['message'] == 'hello world'
  assert parsed['trace_id'] == 'a' * 32
  assert parsed['span_id'] == 'b' * 16
