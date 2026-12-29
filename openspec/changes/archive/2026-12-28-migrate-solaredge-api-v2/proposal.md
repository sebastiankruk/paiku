# Migrate SolarEdge API V1 to V2

## Why

SolarEdge retired the V1 Monitoring API and all legacy 32-character site API keys on 2026-11-03.
The `solaredge_interface` library used by `app/sync.py` only speaks V1 (`?api_key=...`), so every
SolarEdge sync fails unless migrated to API V2.

## What Changes

- Replace `solaredge-interface` (V1) with an in-repo V2 client (`app/ingest/solaredge.py`) exposing
  site data period and 15-minute site energy.
- Move OAuth 2.0 application credentials (`PAIKU_SOLAREDGE_CLIENT_ID` and
  `PAIKU_SOLAREDGE_CLIENT_SECRET`) to **service-level configuration** in `.env` so each user simply
  clicks **Connect SolarEdge** instead of registering their own developer app.
- Retain an optional per-tenant **Fleet Access API Key** mode (`auth_mode = 'fleet'`, `X-API-Key`
  header) stored encrypted per tenant for operators or power users.
- Store per-tenant `refresh_token`, `access_token`, and optional `api_key` encrypted via
  `app/enc.py`. Flag legacy rows as `v1_legacy`.
- Map authentication and retired-API failures to `SolarEdge:-1` with a reconnect prompt; never log
  tokens, secrets, or API keys.

## Capabilities

### New Capabilities

- `solaredge-v2-integration`: Site data period and 15-minute energy calls, service-level OAuth token
  lifecycle, Fleet API key support, error taxonomy, and credit-limit budgeting.
- `solaredge-credentials`: One-click service-level OAuth connect/disconnect flow, optional per-tenant
  Fleet API key storage, non-echoing credential UI, and legacy V1 migration flagging.

## Impact

- Code: `app/config.py`, `paiku.toml`, `.env.example`, `app/ingest/solaredge.py`, `app/sync.py`,
  `app/models/service.py`, `app/profile.py`, `app/templates/profile/service_creds.html`.
- Data: Alembic migration `a5e0b7c2d9f1` on `service.solaredge` (per-tenant OAuth client columns stay
  nullable for backward compatibility and are no longer required).
- Docs/tests: `README.md`, `SECURITY.md`, `CHANGELOG.md`, `tests/test_solaredge_*.py`.
