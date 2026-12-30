# solaredge-v2-integration Specification

## Purpose

TBD - created by archiving change migrate-solaredge-api-v2. Update Purpose after archive.

## Requirements

### Requirement: SolarEdge data is retrieved through the V2 API only

The system SHALL retrieve SolarEdge production data exclusively through the SolarEdge V2 API and
SHALL NOT call any V1 endpoint or use `solaredge-interface`. Every `resolution=QUARTER_HOUR`
energy request SHALL span a time window of at most 12 hours (`to - from <= 12h`).

#### Scenario: Daily sync fetches 15-minute energy in 12-hour chunks

- **WHEN** a sync runs for a tenant with valid V2 credentials and a day without SolarEdge data
- **THEN** the system splits the local day (using the configured timezone, e.g., `Europe/Warsaw`)
  into contiguous `QUARTER_HOUR` requests each spanning at most 12 hours
- **AND** merges, deduplicates by timestamp, and stores `{ts (UTC, naive), value (kWh)}` records

#### Scenario: DST transition days stay within the 12-hour limit

- **WHEN** `get_energy_15min` fetches a 23-hour spring-forward day or a 25-hour fall-back day
- **THEN** every outgoing `QUARTER_HOUR` request satisfies `to - from <= 12 hours`
- **AND** all 15-minute intervals belonging to the local day are returned without duplicates

#### Scenario: Multi-day range is chunked into 12-hour requests

- **WHEN** `get_energy_15min` is called with `end_day > day`
- **THEN** every outgoing `QUARTER_HOUR` request satisfies `to - from <= 12 hours`
- **AND** returned samples cover `[day, end_day]` sorted chronologically

#### Scenario: Initialisation determines the data period

- **WHEN** a sync runs with `initialize=True`
- **THEN** the system obtains the site's data period via V2 and uses its start and end dates

### Requirement: Access tokens are refreshed transparently

For OAuth tenants the system SHALL refresh the access token before expiry using the service-level
OAuth `client_id` and `client_secret`, persist the rotated refresh token encrypted, and retry once
after HTTP 401.

#### Scenario: Token near expiry

- **WHEN** the cached access token expires in under 60 seconds
- **THEN** the system refreshes using the stored refresh token and service OAuth credentials
- **AND** persists rotated tokens encrypted

#### Scenario: Refresh token rejected

- **WHEN** the token endpoint returns 400, 401, or 403
- **THEN** the sync stops with `SolarEdge:-1` and prompts reconnection

### Requirement: Fleet API key authentication is supported

For tenants configured with `auth_mode='fleet'`, the client SHALL send `X-API-Key` using the
tenant's encrypted API key without invoking OAuth refresh endpoints.

#### Scenario: Fleet request header

- **WHEN** a Fleet-mode tenant syncs energy
- **THEN** the request carries `X-API-Key` and no `Authorization: Bearer` header

### Requirement: Failures are classified and do not leak secrets

The system SHALL distinguish authentication errors, transient errors, rate limits, and credit
limits, SHALL include sanitized response error details (such as SolarEdge's JSON `detail` or
`title`) in error messages for `4xx` responses, and SHALL NOT log Authorization headers, tokens,
client secrets, or API keys.

#### Scenario: Bad request surfaces SolarEdge detail

- **WHEN** V2 responds HTTP 400 with a JSON body containing `detail`
- **THEN** the raised `SolarEdgeError` includes the HTTP status and the sanitized `detail` string
- **AND** no Authorization header, token, or client secret appears in the error or logs

#### Scenario: Transient server error

- **WHEN** V2 responds 503 three times in a row
- **THEN** the sync skips the day and retries later without flagging credentials

#### Scenario: Credit limit

- **WHEN** HTTP 429 arrives with `x-ratelimit-remaining-minute` above 0
- **THEN** the request is not retried immediately

#### Scenario: Logging

- **WHEN** any SolarEdge request fails
- **THEN** logs contain status and context without any credential value

### Requirement: API usage stays within the credit budget

The system SHALL enforce configurable daily and per-sync call caps read via `app/config.py`,
counting both data requests and OAuth token refresh requests against the per-tenant daily cap and
pacing multi-chunk syncs by actual HTTP calls performed.

#### Scenario: Cap reached

- **WHEN** a tenant reaches `SOLAREDGE_DAILY_CALL_CAP`
- **THEN** further SolarEdge calls are deferred until the next UTC day

#### Scenario: OAuth token refresh counts toward daily budget

- **WHEN** `SolarEdgeV2Client` refreshes an expired OAuth access token
- **THEN** `service.solaredge.calls_today` increments for the refresh call as well as the subsequent
  data call

#### Scenario: Per-sync call cap paces chunked days

- **WHEN** a tenant has more missing days than `SOLAREDGE_MAX_CALLS_PER_SYNC` allows after 12-hour
  chunking
- **THEN** `PVStatsSync.sync` stops before exceeding `SOLAREDGE_MAX_CALLS_PER_SYNC` HTTP calls and
  defers remaining days to a later sync
