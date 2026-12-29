# Architecture

How paiku is organized, and the invariants that keep it maintainable.

## Overview

Paiku is a multi-tenant Flask 3.1 + SQLAlchemy 2.0 application backed by PostgreSQL 18, served by
Gunicorn behind nginx in Docker Compose, with an optional OpenObserve + OpenTelemetry observability
stack and a standalone stdlib-only `paiku-cli`. The UI uses Jinja2 templates, Bootstrap 5,
ApexCharts, Moment.js, and DateRangePicker (tested with Vitest and Playwright).

```text
app/
  __init__.py          create_app() factory, CSRF, rate limits, ProxyFix, /healthz
  config.py            sole reader of paiku.toml and environment variables
  observability.py     structured JSON logging + OTel tracing (optional SQLAlchemy guard)
  worker.py            SIGTERM-aware background ingest worker loop
  costs_engine.py      tariff seed validation/loader, net-metering savings & divergence checks
  db.py                SQL query loader & calculation sync helpers
  enc.py               Fernet secret encryption with per-request decrypt cache
  fn.py                zero-SQL render(), print_kWh, print_currency, adaptive granularity
  models/              SQLAlchemy models (one module per PostgreSQL schema)
  resources/sql/       parameterized .sql query files (including costs/modelled_savings.sql)
  ingest/              SolarEdge API v2 client (OAuth + Fleet key) and Energa scraper
  templates/           Jinja2 + Bootstrap 5 templates (all POST forms carry csrf_token)
cli/paiku_cli/         standalone stdlib-only CLI (paiku, paiku-installer, paikupresync)
costs/tariffs_seed.json  historical Polish Energa G11 tariff periods with provenance
deploy/                Dockerfile, nginx, entrypoint, wait-for-postgres, OTel collector configs
migrations/versions/   linear Alembic DAG (single head: b2c3d4e5f6a7)
setup/db/              24 ordered PostgreSQL functions & views (scripts/apply_db_ddl.py)
tests/                 real PG18 pytest suite, Vitest JS tests, Playwright E2E suite
```

## Core Architectural Layers

1. **PostgreSQL owns heavy computation:** Time-series aggregation, FIFO virtual net-metering
   (`pv.f_energa_storage`), energy balance (`pv.f_energy`), bill comparison
   (`pv.f_energy_bills_compared`), modelled daily savings (`costs/modelled_savings.sql`), and
   adaptive range truncation (`pv.f_date_trunc`) run inside PostgreSQL 18.
2. **Mandatory tenant isolation:** Every tenant-scoped read, update, and delete on `costs.*`,
   `pv.*`, `service.*`, and `task.*` binds `current_user.tenant_id` from the authenticated session
   and returns `404` for cross-tenant IDs.
3. **Zero database work in `render()`:** `app/fn.py:render()` reads `is_demo_tenant` strictly from
   `flask.g` / session cookie populated at login.
4. **One configuration surface:** `paiku.toml` stores non-credentials; `.env` stores credentials.
   `app/config.py` is the only module permitted to read either.
5. **Security & proxy safety:** `Flask-WTF` enforces CSRF tokens on all `POST` routes; destructive
   routes reject `GET` (`405`). `Flask-Limiter` protects auth endpoints with non-enumerating errors.
   `PUBLIC_URL` governs all email links. Credentials are Fernet-encrypted and never rendered into
   HTML `value` attributes.
6. **Observability:** Structured JSON logs and OTel spans export via OTLP/HTTP to the collector and
   OpenObserve when `OTEL_TRACES_EXPORTER=otlp`.

## Database Schemas

| Schema | Tables / Models | Notes |
| --- | --- | --- |
| `tenant` | `profile`, `user`, `power`, `password_reset_token` | Accounts and installation power/deposit coef |
| `pv` | `solaredge`, `energa`, `energa_storage`, `energy`, `energy_age`, `energy_storage_daily` | Composite `(tenant_id, ...)` indexes (`f1c2e3d4a5b6`) |
| `service` | `solaredge`, `energa` | Encrypted API/portal credentials |
| `task` | `sync` | Sync queue and status history |
| `costs` | `energa_bills`, `energa_tariff` | Monetary columns, limits & provenance (`b2c3d4e5f6a7`) |

See [`docs/SAVINGS.md`](SAVINGS.md) for the net-metering cost and savings methodology.
