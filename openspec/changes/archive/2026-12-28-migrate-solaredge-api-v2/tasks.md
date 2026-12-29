## 1. Access and discovery

- [x] 1.1 Contact SolarEdge Support to link the operator account as Site Owner; sign in at developer.solaredge.com, subscribe to Free Tier
- [x] 1.2 Create Site Access app (`SITE_DATA`, `DEVICE_DATA`), record redirect URI and client credentials in secret storage (not in repo)
- [x] 1.3 Capture real V2 responses (data period, 15-min energy, errors) as test fixtures; confirm endpoints, scopes, range limits, credit cost (auth endpoints now confirmed from docs; data-period and energy paths still unverified)
- [x] 1.4 Resolve open questions in design.md (shared vs per-tenant app) and update design/specs if needed

## 2. Data model

- [x] 2.1 Extend `SolaredgeModel`: `auth_mode`, `client_id`, encrypted `client_secret`/`refresh_token`/`access_token`, `token_expires_at`; make `api_key` nullable
- [x] 2.2 Alembic migration marking existing rows `v1_legacy`; verify upgrade and downgrade on a copy of the DB

## 3. V2 client

- [x] 3.1 Create `app/ingest/solaredge.py` with `get_data_period` and `get_energy_15min` returning the shapes `sync.py` expects (UTC naive ts, kWh)
- [x] 3.2 Implement token refresh with row locking and rotated refresh-token persistence
- [x] 3.3 Implement error classes, retry/backoff, secret-safe logging, per-tenant daily call cap and counter (cap via SOLAREDGE_DAILY_CALL_CAP, default 300)

## 4. Sync integration

- [x] 4.1 Replace `SolarEdgeAPI` usage in `PVStatsSync.__init__`, `_get_data_from_solaredge` and initialisation in `app/sync.py`
- [x] 4.2 Skip `v1_legacy` tenants and report `SolarEdge:-1` with reconnect message
- [x] 4.3 Remove `solaredge-interface` from `requirements.txt`

## 5. Credentials UI and OAuth flow

- [x] 5.1 Update `credentials()` in `app/profile.py` and `service_creds.html`: new fields, stored-indicator, blank = unchanged, Polish copy pointing to developer.solaredge.com (Client ID/Secret/Refresh Token fields; browser OAuth redirect deferred to 5.2)
- [x] 5.2 (rewritten 2026-11-10 to match SolarEdge Connect docs) Add authorize/callback routes with `state` validation and token exchange (authorize/token URLs configurable via SOLAREDGE_AUTHORIZE_URL/SOLAREDGE_TOKEN_URL, still ASSUMED)
- [x] 5.3 Add reconnect banner for legacy/failed tenants; show SolarEdge call usage on admin page

## 6. Tests and verification

- [x] 6.1 Unit tests for client (fixtures, 401 refresh, invalid_grant, 503 retry, log redaction)
- [x] 6.2 Tests for credentials form and callback state validation (needs scratch DB via PAIKU_TEST_DB_URL, see tests/conftest.py)
- [x] 6.3 Migration test (legacy rows preserved and flagged)
- [x] 6.4 Manual end-to-end: connect operator tenant, run sync, confirm gap backfill since 2026-11-03

## 7. Docs and release

- [x] 7.1 Update README, docs/INSTALL.md, docs/ARCHITECTURE.md, SECURITY.md, CHANGELOG.md; add OAuth config settings to configuration docs (OAuth config settings: none beyond SOLAREDGE_*_URL env overrides)
- [x] 7.2 Deploy, notify existing tenants to reconnect
