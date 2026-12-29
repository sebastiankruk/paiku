# solaredge-v2-integration Specification

## Purpose

TBD - created by archiving change migrate-solaredge-api-v2. Update Purpose after archive.

## Requirements

### Requirement: SolarEdge data is retrieved through the V2 API only

The system SHALL retrieve SolarEdge production data exclusively through the SolarEdge V2 API and
SHALL NOT call any V1 endpoint or use `solaredge-interface`.

#### Scenario: Daily sync fetches 15-minute energy

- **WHEN** a sync runs for a tenant with valid V2 credentials and a day without SolarEdge data
- **THEN** the system requests 15-minute site energy via V2
- **AND** stores `{ts (UTC, naive), value (kWh)}` records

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
limits, and SHALL NOT log Authorization headers, tokens, client secrets, or API keys.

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

The system SHALL enforce configurable daily and per-sync call caps read via `app/config.py`.

#### Scenario: Cap reached

- **WHEN** a tenant reaches `SOLAREDGE_DAILY_CALL_CAP`
- **THEN** further SolarEdge calls are deferred until the next UTC day
