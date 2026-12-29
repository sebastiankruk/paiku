# Design: SolarEdge API V2 Migration

## Context

`PVStatsSync` (`app/sync.py`) fetches the site data period on initial sync and 15-minute production
energy on incremental syncs, storing naive UTC `{ts, value}` records in kWh. SolarEdge V1 was retired
on 2026-11-03.

Under V2:

- Base API URL: `https://monitoringapi.solaredge.com/v2`
- Authorization URL: `https://connect.solaredge.com/authorize?client_id=...&external_id=...`
- Token URL: `https://monitoringapi.solaredge.com/v2/oauth2/token`
- Site Access uses OAuth 2.0 authorization code flow (`Authorization: Bearer <access_token>`).
- Fleet Access uses `X-API-Key: <api_key>`.
- SolarEdge Connect echoes `external_id` on callback instead of `state`; we send a per-session CSRF
  nonce in `external_id` and validate it with `hmac.compare_digest`.

## Decisions

1. **Service-level OAuth app credentials.** `PAIKU_SOLAREDGE_CLIENT_ID` and
   `PAIKU_SOLAREDGE_CLIENT_SECRET` live in `.env` (read exclusively by `app/config.py`). Tenants
   click a single **Connect SolarEdge** button; no user creates their own developer app.
2. **Optional per-tenant Fleet API key mode.** Power users can enter a Site ID and Fleet API key
   (`auth_mode = 'fleet'`), encrypted per tenant and sent as `X-API-Key`.
3. **Thin in-repo client (`SolarEdgeV2Client`).** Keeps `sync.py` simple and testable with fake HTTP
   sessions and explicit call-budget tracking.
4. **Backwards-compatible migration.** Legacy rows are marked `v1_legacy`. Existing `client_id` /
   `client_secret` columns remain nullable for safe upgrades without dropping historical data.
5. **Error taxonomy.** `SolarEdgeAuthError` (401/403/410, invalid grant) surfaces as `SolarEdge:-1`;
   `SolarEdgeTransientError` (5xx, network, rate limit 429) retries with backoff;
   `SolarEdgeCreditLimitError` (429 with remaining minute budget) stops retrying immediately.
6. **Non-echoing UI & POST-only disconnect.** Stored secrets are never rendered into HTML inputs;
   disconnecting SolarEdge requires `POST` with CSRF token.
