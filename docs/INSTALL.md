# Installing paiku

Two paths: **Docker Compose** (recommended for all new deployments) and **bare metal** (retained
as a rollback target).

## Docker Compose (Recommended)

Requirements: Docker Engine with Compose v2, and optional Python 3.12+ for `make` helper targets.

### 1. Clone and configure

```sh
git clone https://github.com/sebastiankruk/paiku.git
cd paiku
make ensure-secrets       # creates .env (mode 0600) with generated secrets
```

`paiku.toml` holds every committed non-credential setting; `.env` holds every credential.
To enable one-click SolarEdge V2 OAuth onboarding for users, add `PAIKU_SOLAREDGE_CLIENT_ID` and
`PAIKU_SOLAREDGE_CLIENT_SECRET` to `.env`.

### 2. Start the stack

```sh
# Local preview with OpenObserve + OTel Collector (ports 8085 / 5435 / 5085)
make preview-up

# Or build and run directly from source
make start
```

`deploy/docker-entrypoint.sh` waits for PostgreSQL 18, initializes fresh databases (creating
tables, stamping `a5e0b7c2d9f1`, and applying additive Alembic migrations through `head`) or runs
`flask db upgrade` on existing databases, applies all 24 SQL functions/views via
`scripts/apply_db_ddl.py`, and launches Gunicorn (or `python -m app.worker` for the worker
container).

### 3. Using standalone `paiku-cli`

```sh
make build-cli-package
python3 dist/cli/paiku.pyz install --dir /opt/paiku --public-url https://paiku.example.com/
python3 dist/cli/paiku.pyz start --dir /opt/paiku --monitoring
python3 dist/cli/paiku.pyz doctor --dir /opt/paiku
```

## Bare Metal (Rollback Path)

Tested on Ubuntu with Python 3.12 and PostgreSQL 14–18.

```sh
cp .env.example .env      # fill in required secrets (use `openssl rand -hex 24` for DB password)
sudo ./install.sh         # installs packages, .venv, and initializes PostgreSQL
flask db upgrade
python scripts/apply_db_ddl.py
```

See [`docs/DEPLOYMENT.md`](DEPLOYMENT.md) for systemd, nginx, and cron configuration.

## Upgrading Existing Databases

Always back up before upgrading:

```sh
pg_dump -Fc -U pvuser pvstats > pvstats-backup.dump
flask db upgrade
python scripts/apply_db_ddl.py --no-schemas
```

PostgreSQL 14 dumps restore cleanly into PostgreSQL 18 (`postgres:18-alpine` mounts volumes at
`/var/lib/postgresql`).
