# Paiku — Agent Entry Point (`AGENTS.md`)

Welcome to **paiku** — self-hosted photovoltaic production (SolarEdge API v2) and consumption
(Energa scraper) monitoring built with Flask 3, SQLAlchemy 2, PostgreSQL 18, Bootstrap 5, Docker,
and OpenObserve/OpenTelemetry.

## Canonical Agent Layout

All project rules, skills, and workflows live in **one** place: `.agents/`. Every other tool
directory is a relative symlink into `.agents/`:

| Tool Path | Symlink Target |
| --- | --- |
| `.agent` | `.agents` |
| `.opencode/skills`, `.github/skills`, `.gemini/skills`, `.claude/skills` | `../.agents/skills` |
| `.opencode/commands`, `.opencode/agents` | `../.agents/workflows` |
| `.github/copilot.md` | `../.agents/rules/paiku-standards.md` |

Add new rules, skills, and workflows under `.agents/` **only** — never duplicate files into
tool-specific directories.

## Key References

- Project rules & invariants: [`.agents/rules/paiku-standards.md`](.agents/rules/paiku-standards.md)
- Roadmap & planned milestones: [`docs/ROADMAP.md`](docs/ROADMAP.md)
- Specs & change proposals: [`openspec/`](openspec/)
- Local notes (gitignored symlink): `.context/notes/plan/`
- Configuration rule: `paiku.toml` (committed non-credentials) + `.env` (gitignored credentials only)

## Knowledge Tool Duo

Each knowledge tool answers a distinct question:

- **CodeGraph** (`scripts/codegraph.sh` / `make codegraph-sync`): *"Where is symbol X defined, who
  calls it, and what breaks if I change it?"*
- **MemPalace** (`--wing paiku`, `make mempalace-status`): *"Why did we make an architectural
  decision in earlier releases?"*

Post-session knowledge sync uses **only** `make knowledge-sync` (fast session transcript sync +
CodeGraph). Full MemPalace indexing (`make knowledge-sync-full`) is manual/off-peak only and
strictly scoped to `--wing paiku`.

## Essential Commands

```sh
make help               # List all available targets
make lint-all           # Run Python, Markdown, licence, third-party, config, docs, and symlink checks
make secret-scan        # Fail-closed gitleaks scan (history + working tree)
make test               # Run backend (real PostgreSQL), scripts, CLI, and frontend JS tests
make test-e2e           # Run Playwright E2E suite against docker-compose.e2e.yml
make validate-openspec  # Validate OpenSpec specifications
make validate-nginx     # Validate nginx configuration with nginx -t
make preview-up         # Start local preview stack (non-colliding ports 8085/5435/5085)
make build-cli-package  # Build standalone paiku-cli wheel, sdist, zipapp, and checksums
make knowledge-sync     # Sync agy transcripts + CodeGraph (<45s)
```

## Release Rule

The canonical version lives in `pyproject.toml` `[project].version` and is synchronized into
`version.py`, `package.json`, `package-lock.json`, `cli/pyproject.toml`, and
`cli/paiku_cli/__init__.py` by `python scripts/version.py sync`. Never edit generated version
declarations by hand. Releases ship via `release/X.Y.Z` or `hotfix/X.Y.Z` branches validated by
`python scripts/validate_release.py`.
