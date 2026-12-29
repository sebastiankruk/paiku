# Contributing to paiku

Paiku monitors photovoltaic production (SolarEdge API v2) and household consumption (Energa
scraper) with Flask 3.1, SQLAlchemy 2.0, PostgreSQL 18, Docker Compose, and OpenObserve/OTel. It
is licensed under `AGPL-3.0-or-later`.

## Getting Set Up

```sh
make ensure-secrets       # creates .env (mode 0600)
make preview-up           # starts web, worker, postgres, nginx, OpenObserve (8085/5435/5085)
make help                 # lists all developer, test, lint, and knowledge targets
```

## Project Conventions

- **Canonical agent layout:** Project rules, skills, and workflows live in `.agents/` only.
  Other tool directories (`.agent`, `.opencode/*`, `.github/*`, `.gemini/skills`, `.claude/skills`)
  are relative symlinks checked by `python scripts/check_symlinks.py`.
- **Configuration:** Non-credentials go in `paiku.toml`; credentials go in `.env` and
  `.env.example`. Read settings only through `app/config.py`.
- **Versioning:** `pyproject.toml` `[project].version` is canonical. Run
  `python scripts/version.py sync` to update generated files (`version.py`, `package.json`,
  `package-lock.json`, `cli/pyproject.toml`, `cli/paiku_cli/__init__.py`).
- **Commits & branches:** Use Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`).
  Ship releases via `release/X.Y.Z` or `hotfix/X.Y.Z` branches (see
  [`docs/RELEASE_PROCESS.md`](RELEASE_PROCESS.md)).
- **Code style:** Two-space indentation in existing Python modules, `ruff check` clean, AGPL-3.0
  header on every first-party file, sargable SQL timestamp ranges, and markdownlint-clean docs.

## Verification Gates

Run the full quality, security, and test suites before opening a pull request:

```sh
make lint-all             # ruff, mypy, license, third-party, config, docs, badges, symlinks, gitleaks, markdownlint, shellcheck, OTel
make validate-nginx       # real nginx -t check
make validate-openspec    # validate OpenSpec specifications
make audit-deps           # pip-audit + npm audit
make test                 # real PostgreSQL 18 pytest, script tests, Vitest JS tests
make test-e2e             # Playwright E2E suite against docker-compose.e2e.yml
make build-cli-package    # standalone paiku-cli wheel, sdist, zipapp, SHA256SUMS.txt
```

## Knowledge Tools

- **CodeGraph** (`scripts/codegraph.sh`): AST symbol search, callers/callees, and blast radius.
- **MemPalace** (`--wing paiku`, strictly isolated): historical architectural decisions.
- Post-session sync: `make knowledge-sync` (sanitized transcript sync + CodeGraph, `<45s`).
