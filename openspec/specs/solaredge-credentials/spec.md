# solaredge-credentials Specification

## Purpose

TBD - created by archiving change migrate-solaredge-api-v2. Update Purpose after archive.

## Requirements

### Requirement: OAuth credentials are configured at the service level

The system SHALL read SolarEdge OAuth `client_id` and `client_secret` from service configuration
(`PAIKU_SOLAREDGE_CLIENT_ID`, `PAIKU_SOLAREDGE_CLIENT_SECRET` via `app/config.py`), so individual
tenants connect with a single **Connect SolarEdge** action without entering app credentials.

#### Scenario: One-click OAuth connect

- **WHEN** service-level OAuth credentials are configured and a tenant clicks **Connect SolarEdge**
- **THEN** the tenant is redirected to SolarEdge Connect with the service `client_id` and a session
  CSRF nonce as `external_id`

#### Scenario: OAuth callback creates or updates tenant record

- **WHEN** SolarEdge calls back with a valid `external_id`, `code`, and numeric `site_id`
- **THEN** tokens are exchanged using service OAuth credentials and stored encrypted with
  `auth_mode='oauth'`

### Requirement: Optional per-tenant Fleet API key mode

The system SHALL allow tenants to configure `auth_mode='fleet'` with a Site ID and Fleet API key
stored encrypted per tenant.

#### Scenario: Saving Fleet key

- **WHEN** a tenant submits a Site ID and Fleet API key
- **THEN** the key is stored encrypted and `auth_mode` is set to `fleet`

### Requirement: Stored SolarEdge secrets are never rendered

The credentials page SHALL show a stored indicator rather than decrypted secret values, and blank
submissions SHALL leave stored secrets unchanged.

#### Scenario: Viewing stored credentials

- **WHEN** a tenant with stored credentials loads `/profile/credentials`
- **THEN** the HTML contains no decrypted token, secret, or API key

### Requirement: Authorisation callback is protected

The OAuth callback SHALL validate the per-session `external_id` nonce in constant time and reject
missing or mismatched values without mutating stored credentials.

#### Scenario: Mismatched external_id

- **WHEN** the callback receives a wrong or missing `external_id`
- **THEN** no tokens are stored and the user receives an error message

### Requirement: Legacy V1 records require reconnection

Existing rows flagged `v1_legacy` SHALL NOT be used for API calls and SHALL show a reconnect prompt.

#### Scenario: Migrated tenant syncs

- **WHEN** a sync runs for a `v1_legacy` tenant
- **THEN** no SolarEdge HTTP call is issued and status `SolarEdge:-1` is recorded
