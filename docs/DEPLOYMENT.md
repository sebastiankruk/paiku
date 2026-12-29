# Deploying paiku

[INSTALL](INSTALL.md) covers initial setup. This document covers running paiku in production behind a
reverse proxy with observability and scheduled ingestion.

## Container Topology

```text
Internet ──► TLS Proxy ──► nginx (:8085) ──► web (Gunicorn :5000) ──► postgres (PostgreSQL 18)
                                                 │
                                                 ├──► otel-collector (:4318) ──► openobserve (:5085)
worker (python -m app.worker) ───────────────────┘
```

- `docker-compose.prebuilt.yml` runs prebuilt GHCR images (`ghcr.io/sebastiankruk/paiku` and
  `ghcr.io/sebastiankruk/paiku-nginx`).
- `docker-compose.monitoring.yml` adds OpenObserve (`v0.91.5`) and OpenTelemetry Collector Contrib
  (`0.157.0`), configured by `deploy/otel-collector-local.yaml` or `deploy/otel-collector-prod.yaml`.
- PostgreSQL 18 stores data under `/var/lib/postgresql` (volume `postgres_data`).
- Host bind ports default to non-colliding loopback ports (`8085`, `5435`, `5085`, `4327`, `4328`).

## Proxy & `PUBLIC_URL`

Set `public_url` in `paiku.toml` (or `PUBLIC_URL` in `.env`) to your canonical HTTPS origin with a
trailing slash. All email confirmation and password-reset URLs are constructed exclusively from
`PUBLIC_URL`, never from the incoming `Host` header.

Set `trusted_proxy_hops` (`TRUSTED_PROXY_HOPS`) to match the number of reverse proxies in front of
Gunicorn (`0` when exposed directly, `1` behind nginx or Cloudflare Tunnel).

Validate nginx syntax at any time:

```sh
make validate-nginx
```

## Observability

Set `OTEL_TRACES_EXPORTER=otlp` and `OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318` to
ship traces and structured JSON logs to OpenObserve. Set `OTEL_TRACES_EXPORTER=none` for no-op
mode. Validate collector YAML configs (and ensure zero embedded credentials) with:

```sh
make validate-observability
```

## Operations & CLI

```sh
make deploy-sync DIR=/opt/paiku        # sync runtime compose/deploy assets
make deploy-verify DIR=/opt/paiku      # validate directory structure & .env secrets
make monitoring-start                  # launch OpenObserve + OTel collector
make clone src_loc=... src_name=prod dst_loc=... dst_name=preview
```

Or use the standalone `paiku-cli` (`paiku start`, `paiku stop`, `paiku backup`, `paiku doctor`,
`paiku sync`).

## Historical Bare-Metal Files

Legacy systemd (`setup/systemd/system/paiku.service`), nginx
(`setup/nginx/sites-available/paiku.example.conf`), uWSGI (`paiku.ini`), and cron
(`setup/crontab`) files remain available as a rollback target.
