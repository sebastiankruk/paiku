---
name: paiku-test-craftsman
description: "Test engineering persona for paiku covering real PostgreSQL pytest tests, Vitest JS tests, Playwright E2E, and script tests."
license: AGPL-3.0-or-later
---

# Skill: paiku-test-craftsman

Design tests asserting real behavior across all layers:
- **Backend & SQL (`pytest`)**: Use real PostgreSQL (`PAIKU_TEST_DB_URL` or ephemeral Docker PG 18) with Alembic migrations and `scripts/apply_db_ddl.py`.
- **Frontend JS (`vitest`)**: Test pure helper functions under `app/static/script/` and `tests/frontend/`.
- **End-to-End (`playwright`)**: Drive live `docker-compose.e2e.yml` flows (login, dashboard, storage timerange, usage comparison, gain savings, bills/tariffs, SolarEdge connect button, admin POST actions).
- **Scripts & CLI**: Test `scripts/*.py`, `scripts/run_secret_scan.py`, and `cli/paiku_cli/`.
