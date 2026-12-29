# Installing paiku

Three paths: **standalone `paiku-cli` with prebuilt images** (recommended for all production and
self-hosted deployments — no git checkout required), **Docker Compose from source** (for local
development or preview builds), and **bare metal** (rollback path).

## 1. Standalone `paiku-cli` + Prebuilt Images (Recommended)

Requirements: Docker Engine with Compose v2, Python 3.12+ (stdlib only — no `pip install` needed),
and `curl`.

### Download and verify the CLI bundle

```sh
curl -fsSL -O https://github.com/sebastiankruk/paiku/releases/latest/download/paiku.pyz
curl -fsSL -O https://github.com/sebastiankruk/paiku/releases/latest/download/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
```

`paiku.pyz` bundles `docker-compose.prebuilt.yml` and `docker-compose.monitoring.yml` and
pulls prebuilt images from `ghcr.io/sebastiankruk/paiku` and `ghcr.io/sebastiankruk/paiku-nginx`.

### Configure and start

```sh
python3 paiku.pyz install --dir /opt/paiku --public-url https://paiku.example.com/
python3 paiku.pyz start --dir /opt/paiku --monitoring
python3 paiku.pyz doctor --dir /opt/paiku
```

`install` generates `.env` (mode `0600`) with fresh secrets while preserving any existing
`PAIKU_SECURITY_PASSWORD_SALT` (unless `--rotate-secrets` is passed). To enable one-click
SolarEdge V2 OAuth onboarding for users, set plaintext `PAIKU_SOLAREDGE_CLIENT_ID` and
`PAIKU_SOLAREDGE_CLIENT_SECRET` in `.env` (or pass them via the interactive installer).

`deploy/docker-entrypoint.sh` waits for PostgreSQL 18, initializes fresh databases (creating
tables, stamping `a5e0b7c2d9f1`, and applying additive Alembic migrations through `head`) or runs
`flask db upgrade` on existing databases, applies all 24 SQL functions/views via
`scripts/apply_db_ddl.py`, and launches Gunicorn (or `python -m app.worker` for the worker
container).

### Migrating an existing production database

1. Pre-seed `.env` with production's exact existing `PAIKU_SECURITY_PASSWORD_SALT` (so encrypted
   Energa credentials keep decrypting without re-entry) and plaintext SolarEdge OAuth credentials.
2. Back up and restore your database dump (see below), then start the stack.
3. Verify secret decryption across all tenants without printing any secret values:

```sh
docker compose -f /opt/paiku/docker-compose.prebuilt.yml exec -T web flask data verify_secrets
```

### Upgrading to a newer release

```sh
python3 paiku.pyz upgrade --dir /opt/paiku
```

## 2. Docker Compose from Source (Development / Preview)

Requirements: Docker Engine with Compose v2 and Python 3.12+ for `make` helper targets.

```sh
git clone https://github.com/sebastiankruk/paiku.git
cd paiku
make ensure-secrets       # creates .env (mode 0600) with generated secrets
make preview-up           # local preview with OpenObserve + OTel Collector (8085 / 5435 / 5085)
# or: make start
```

`paiku.toml` holds every committed non-credential setting; `.env` holds every credential.

To build `paiku.pyz` locally from a checkout:

```sh
make build-cli-package
python3 dist/cli/paiku.pyz install --dir /opt/paiku --public-url https://paiku.example.com/
```

## 3. Bare Metal (Rollback Path)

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
