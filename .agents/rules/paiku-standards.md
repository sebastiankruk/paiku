---
trigger: always_on
description: "Global coding standards, invariants, and architectural rules for paiku."
---

# Paiku Coding Standards & Invariants

## Core Architectural Invariants

- **PostgreSQL Owns the Expensive Computation**: Time-series aggregation, virtual net-metering FIFO storage (`pv.f_energa_storage`), energy balance (`pv.f_energy`), billing comparison (`pv.f_energy_bills_compared`), and adaptive truncation (`pv.f_date_trunc`) live in `setup/db/functions/**` and `setup/db/views/**`. Load them deterministically via `scripts/apply_db_ddl.py`.
- **Mandatory Tenant Isolation**: Every tenant-scoped read, update, and delete on `costs.*`, `pv.*`, `service.*`, and `task.*` MUST carry `tenant_id == current_user.tenant_id` taken from the authenticated session — never trust a request parameter alone. Return `404` for cross-tenant object IDs.
- **Zero Database Work in `render()`**: Shared template rendering helpers (`app/fn.py:render()`) must not issue extra SQL queries on every page render. Cache `is_demo` on `current_user` / request context / session.
- **One Configuration Surface**: `paiku.toml` holds every committed non-credential setting; `.env` holds every credential. `app/config.py` is the only module permitted to read configuration files or environment variables.
- **Single Version Source**: `pyproject.toml` `[project].version` is canonical. Run `python scripts/version.py sync` to update generated files (`version.py`, `package.json`, `package-lock.json`, `cli/pyproject.toml`, `cli/paiku_cli/__init__.py`).
- **One Agent Source**: Edit rules, skills, and workflows only inside `.agents/`. Run `python scripts/check_symlinks.py` after structural edits.
- **Stack Discipline**: Backend is Python 3.12+, Flask 3.x, SQLAlchemy 2.x, PostgreSQL 18 (psycopg 3), Gunicorn, OpenTelemetry/OpenObserve. Frontend is Jinja2 templates + Bootstrap 5 + ApexCharts + Moment.js + DateRangePicker (plus Vitest for JS helpers and Playwright for E2E). Do not introduce unrelated stacks.
- **CSRF & Method Safety**: All state-changing endpoints require `POST` + Flask-WTF CSRF token. `GET` requests must never mutate state or delete records.
- **Secret Encryption & Redaction**: Store Energa passwords and SolarEdge credentials/tokens encrypted via `app/enc.py` (Fernet derived from `SECURITY_PASSWORD_SALT` + `tenant_uuid`). Never render decrypted credentials into HTML `value` attributes or write meter readings/tokens to logs.
- **Linear Alembic DAG**: Every schema change ships as an Alembic revision under `migrations/versions/` with `len(revision) <= 32` and the AGPL-3.0-or-later header. Maintain a single head.
- **Planning & Specs**: Specification-driven development lives in `openspec/` (**Explore -> Propose -> Apply -> Sync -> Archive**).

## Coding Style & Conventions

- **Commits**: Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`, `refactor:`).
- **Python**: Two-space indent matching existing codebase modules, 100-column line length (`[tool.black]` / `pyproject.toml`), type annotations on new public functions, AGPL-3.0-or-later header on every first-party source file.
- **SQL**: Use sargable timestamp range bounds (`col >= :start AND col < :end`) rather than casting indexed columns inside `WHERE` predicates.
- **Markdown**: ATX headings (`#`), fenced code blocks tagged with language (`sh`, `bash`, `python`, `sql`), passing `npx --yes markdownlint-cli2@0.23.3`.
- **Testing**: Write backend/SQL tests against real PostgreSQL (`pytest`), JS helper tests (`vitest`), and E2E tests (`playwright`). Never rely on SQLite to test PostgreSQL window functions or `generate_series`.

## Knowledge Tools

- **CodeGraph** (`scripts/codegraph.sh query|node|callers|callees|impact|affected`): Use first for AST symbol navigation and blast-radius checks.
- **MemPalace** (`--wing paiku`, strictly isolated from other projects): Use for historical architectural decisions. Never run full mining automatically at session end; post-session sync is limited to `make knowledge-sync`.
- **Secret Scan**: Run `make secret-scan` before committing or pushing.
