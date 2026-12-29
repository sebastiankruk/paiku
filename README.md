# Paiku

<p align="center">
  <a href="https://github.com/sebastiankruk/paiku/releases/latest"><img alt="release" src="https://img.shields.io/github/v/release/sebastiankruk/paiku?label=release"></a>
  <a href="https://github.com/sebastiankruk/paiku/actions/workflows/quality.yml"><img alt="ci" src="https://img.shields.io/github/actions/workflow/status/sebastiankruk/paiku/quality.yml?label=ci"></a>
  <a href="LICENSE"><img alt="licence: AGPL-3.0-or-later" src="https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue.svg"></a>
  <img alt="python 3.12" src="https://img.shields.io/badge/python-3.12-blue.svg">
  <img alt="flask 3.1" src="https://img.shields.io/badge/flask-3.1-000.svg">
  <img alt="sqlalchemy 2.0" src="https://img.shields.io/badge/sqlalchemy-2.0-000.svg">
  <img alt="postgresql 14+" src="https://img.shields.io/badge/postgresql-14%2B-336791.svg">
</p>

Tracking the production and consumption of energy from a photovoltaic installation, so the
two can be compared. Production is read through SolarEdge's own Monitoring API. Consumption is
scraped from the Energa customer portal, because that is the only way to get it.

![example screenshot](example-screenshot.png "The default dashboard: production and consumption on one chart")

Self-hosted, one host, one database. Licensed under
[AGPL-3.0-or-later](LICENSE); see [Licence](#licence) if you run it as a service.

## What it does

- Imports production readings from SolarEdge at whatever resolution the inverter reports.
- Imports consumption readings from Energa hourly.
- Puts them on one timeline, so self-consumption and export are visible rather than inferred.
- Works out what the energy was worth under Polish prosumer settlement rules, and what a
  battery would have changed — see [Bills related to PV in Poland](#bills-related-to-pv-in-poland).

## Requirements

- Python 3.12. `pyproject.toml` declares `requires-python = ">=3.12"`, and
  `setup/install-paiku-env.sh` refuses anything else.
- PostgreSQL 14 or later. 18 is what development runs against.
- A SolarEdge inverter, and an API v2 app registered at
  [developer.solaredge.com](https://developer.solaredge.com/) (the V1 Monitoring API and its keys
  were retired on 2026-11-03). Operators configure `PAIKU_SOLAREDGE_CLIENT_ID` / `_SECRET` once in
  `.env` for one-click "Connect SolarEdge" OAuth; tenants may also supply a Fleet Access API key.
- Nothing to install for the Energa scraper beyond `requirements.txt`. It drives a `mechanize`
  browser and parses HTML with `beautifulsoup4`, so there is no browser binary, no WebDriver and
  no headless display — which is also why the deployment needs no extra system package. Earlier
  versions drove the portal with Selenium and needed a Chromium and a matching driver; both were
  dropped when the portal turned out to work through plain form posts (issue #134).

## Install

**Recommended — source-free `paiku-cli` + prebuilt GHCR images (no git checkout required):**

```sh
curl -fsSL -O https://github.com/sebastiankruk/paiku/releases/latest/download/paiku.pyz
python3 paiku.pyz install --dir /opt/paiku --public-url https://paiku.example.com/
python3 paiku.pyz start --dir /opt/paiku --monitoring
python3 paiku.pyz doctor --dir /opt/paiku
```

See [`docs/INSTALL.md`](docs/INSTALL.md) for checksum verification and migration notes.

**Or build and run from source:**

```sh
git clone https://github.com/sebastiankruk/paiku.git
cd paiku
make ensure-secrets       # provisions .env (mode 0600) with generated secrets
make preview-up           # builds images and starts web, worker, postgres, nginx + OpenObserve
```

**Bare-metal rollback path:**

```sh
cp .env.example .env      # then fill it in — see below
sudo ./install.sh         # installs system packages, venv, and initializes database
```

### Two files, one rule

```text
paiku.toml    committed     every setting that is not a credential
.env          not committed every credential
```

That is the whole rule: **committed file unless it is a credential.** A value in `.env`
overrides `paiku.toml`, and an environment variable overrides both. There is no third level —
a setting neither file supplies fails at startup, naming itself, rather than falling back to a
default held somewhere else.

`.env.example` lists every credential with a comment naming what breaks without it. Four are
required and the application refuses to start without them:

```sh
openssl rand -base64 32     # PAIKU_SECRET_KEY
openssl rand -base64 32     # PAIKU_SECURITY_PASSWORD_SALT
openssl rand -hex 24        # the password in PAIKU_DB_URL, and PAIKU_POSTGRES_PASSWORD
```

The database password is **one value written once**. `PAIKU_DB_URL` and
`PAIKU_POSTGRES_PASSWORD` are the same credential in two places — the application connects with
one and `setup/grant-rights.sh` gives the database role the other — and the two are checked
against each other at startup, because a deployment where they disagree fails with an
authentication error that looks like a PostgreSQL fault and is not.

`openssl rand -hex 24` rather than `-base64` is not a preference: the password appears inside a
URL, and a `/`, `@`, `#`, `:` or a space in a password breaks the URL's own parsing. Hex never
needs encoding.

### Verify what you changed

```sh
python3 scripts/check_config.py     # every setting declared, no credential in paiku.toml
python3 scripts/check_docs.py       # this file matches what the tooling actually does
python3 scripts/version.py check    # one version, declared once
python3 scripts/build_release.py    # the release artefact contains its own configuration
```

## Running it

The sync is per tenant, and takes that tenant's UUID:

```sh
./paiku-cli.sh data sync <tenant-uuid>          # incremental
./paiku-cli.sh data sync <tenant-uuid> true     # initial import — years of data, minutes
```

`flask data --help` lists the rest: `initdb` creates the tables, `schedule_syncs` and
`run_sync` are what the cron job uses, `update_calculations` recomputes the cost figures, and
`get_password_hash` produces a hash for a row you are inserting by hand.

> `./sync.sh -i` appeared in earlier versions of this file and does not do what it looks
> like. `sync.sh` passes its first argument straight through as the tenant, so `-i` reaches
> `data sync` as the tenant UUID rather than as the initial-import flag. Use the commands
> above.

Behind a proxy? `setup/nginx/sites-available/paiku.example.conf` is a documented starting
point with the three values you have to substitute. It records two mistakes it used to contain
so they are not reintroduced: its socket path did not match `paiku.ini`, and its commented
fallback named the wrong port.

## Built with

Flask 3.1 and SQLAlchemy 2.0 on Python 3.12, PostgreSQL 18, Gunicorn, Docker Compose, OpenObserve
and OpenTelemetry, Bootstrap 5, ApexCharts, Vitest, and Playwright. Production readings come via
`requests` against SolarEdge API v2 (OAuth or Fleet Access key). Consumption is scraped via
`mechanize` and `beautifulsoup4` against the Energa Mój Licznik portal because Energa publishes no
consumer API.

## Documentation

| Document | For |
| --- | --- |
| [`docs/INSTALL.md`](docs/INSTALL.md) | Installing, including Docker |
| [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) | Running it: systemd, nginx, cron |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | How the code and the schema are organised |
| [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) | Conventions, and how to add a setting |
| [`docs/RELEASE_PROCESS.md`](docs/RELEASE_PROCESS.md) | Versioning and how a release is cut |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | What is planned, and in which version |
| [`docs/SAVINGS.md`](docs/SAVINGS.md) | Net-metering cost & savings methodology and assumptions |
| [`SECURITY.md`](SECURITY.md) | Reporting a vulnerability and pre-public checklist |
| [`LICENSING.md`](LICENSING.md) | Why AGPL, and what it asks of you |
| [`CHANGELOG.md`](CHANGELOG.md) | What changed in each release |
| [`openspec/`](openspec/) | Every change: the proposal, the design, the rejected alternatives |

## Roadmap

Planned work, one version at a time, in `docs/ROADMAP.md`. The short version:

| Version | Change | Status |
| --- | --- | --- |
| 0.10.0 | One version, a changelog, a verified release artefact | done |
| 0.11.0 | Licence notices, documentation, CI workflow, single configuration surface | released |
| 0.12.0–0.19.0 | Secret scanning, OpenObserve/OTel, canonical `.agents/` + CodeGraph/MemPalace, `PUBLIC_URL` & Docker Compose + `paiku-cli`, Flask 3.1 + SolarEdge V2 OAuth/Fleet, real PG18 pytest + Vitest + Playwright E2E, tenant isolation + CSRF + rate limits + composite indexes, cost & savings engine (`/dashboard/gain`) | shipped in 0.19.0 |

All 13 OpenSpec changes are archived under `openspec/changes/archive/` with 31 validated specs
promoted to `openspec/specs/`. Real PostgreSQL 18 pytest, Vitest, and Playwright E2E suites run
locally (`make test`, `make test-e2e`) and in `.github/workflows/quality.yml`.

## Contributing

`docs/CONTRIBUTING.md` has the conventions, the commit messages, and how to add a setting.
Bug reports and feature requests use the GitHub templates in `.github/ISSUE_TEMPLATE/`.

Work is specified before it is written: `openspec/` holds a proposal, a design and a
specification for each change, including the alternatives that were rejected and why. Those
documents are committed, so the reasoning survives the person who had it.

Contributions keep the licence. See [`LICENSING.md`](LICENSING.md) for what a patch must
carry; there is no CLA to sign.

## How it is put together

```text
app/
  config.py            every setting, resolved once, validated at import
  models/              SQLAlchemy models, one module per PostgreSQL schema
  resources/sql/       the queries, as .sql files rather than Python strings
  ingest/              one module per supplier: scrape, parse, insert
  templates/           Jinja and Bootstrap
setup/
  db/                  schemas, roles, grants, functions and views as .sql
  init-paiku.sh        create the database, the role and the tables
  grant-rights.sh      apply a script from setup/db/ with the role's name from .env
paiku.toml             committed configuration
```

The database schema is managed by Alembic (`migrations/versions/`) with deterministic SQL
functions and views applied via `scripts/apply_db_ddl.py` (automatically invoked by
`deploy/docker-entrypoint.sh`). Fresh databases initialize from SQLAlchemy models, stamp
`a5e0b7c2d9f1`, and apply additive migrations through `head`.

## Licence

paiku is free software under the **GNU Affero General Public License, version 3 or (at your
option) any later version** — SPDX `AGPL-3.0-or-later`. The full text is in
[`LICENSE`](LICENSE); [`LICENSING.md`](LICENSING.md) sets out why, and what it asks of you.

Because this is a network server. The AGPL extends the copyleft obligation to conveyance over
a network, so if you run a modified version and someone else interacts with it, you owe them
the source of your modifications. GPL alone would not: it conditions *distribution*, and a
modified deployment serving users distributes nothing.

The `or later` clause means a recipient may use AGPL-3.0 or any later version. `LICENSE`,
`pyproject.toml`, `package.json`, `LICENSING.md` and this file are all checked for agreement
by `scripts/check_license.py`.

Running it for yourself, unmodified, obliges you of nothing. A paid deployment is not a
licence violation: the trigger is conveyance, not charging.

## Acknowledgements

Vendored in `app/static/`, each under its own licence and copyright:

| Component | Licence |
| --- | --- |
| [ApexCharts](https://apexcharts.com/) 3.45.0 | MIT |
| [bootstrap-table](https://github.com/wenzhixu/bootstrap-table) 1.21.4 | MIT |
| [Moment.js](https://momentjs.com/) | MIT |
| [DateRangePicker](https://www.daterangepicker.com/) | MIT |
| [CookieAlert](https://cookiealert.orestbida.com/) | MIT |
| [Bootstrap](https://getbootstrap.com/) 5 | MIT |

Photography on the landing page, each credited in place and reused under its stated licence:

- *Crab Nebula* — NASA Goddard Photo and Video, CC BY 2.0
- *Bombillos de Bajo Consumo* — NeoGaboX, CC BY 2.0
- *Energy saving lightbulbs* — Paul Keller, CC BY 2.0
- *Energy saving can be easy* — Musician, marketer, human, CC0 1.0

The two data sources are not the same kind of company.

Production comes from [SolarEdge](https://www.solaredge.com/), which is not a supplier: it is
the manufacturer of the inverter, founded in Israel and headquartered in California. paiku reads
your inverter's own measurements through SolarEdge's documented Monitoring API, using your
SolarEdge API v2 credentials (OAuth Client ID/Secret, or a Fleet Access key).

Consumption comes from [Energa](https://www.energa.pl/), a Polish energy supplier, through its
retail customer portal [Mój Licznik](https://mojlicznik.energa-operator.pl/). Energa publishes no
API for consumption readings, so paiku logs into that portal as you would, and scrapes the
figures out of the page.

If you would rather that data did not leave your machine: it does not. Every scrape and every
query runs against the database on the host you installed this on. The only network traffic is to
SolarEdge and to Energa, each over credentials you supply yourself — your SolarEdge API v2
credentials and your Mój Licznik login. There is no telemetry, no error reporting to anyone else,
and no third party in the path.

## Bills related to PV in Poland

- [Art. 4 — Rozliczenie ilości energii elektrycznej wprowadzonej i pobranej z sieci przez prosumenta](https://sip.lex.pl/akty-prawne/dzu-dziennik-ustaw/odnawialne-zrodla-energii-18182244/art-4)
- [Art. 40 — Obowiązek zakupu energii elektrycznej](https://sip.lex.pl/akty-prawne/dzu-dziennik-ustaw/odnawialne-zrodla-energii-18182244/art-40)
