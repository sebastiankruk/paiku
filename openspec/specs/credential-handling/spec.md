# credential-handling Specification

## Purpose

Defines that stored third-party credentials are never disclosed by a response, that demonstration
mode is not an authentication bypass, and that sensitive values do not reach logs or error output.

## Requirements

### Requirement: Stored third-party credentials are never rendered into a response

Where the application holds an encrypted SolarEdge API key or Energa account password, no response
SHALL contain the decrypted value. The credentials form SHALL indicate that a credential is stored
without disclosing it, and submitting an empty value SHALL mean "leave the stored credential
unchanged". Submitting a non-empty value SHALL replace it.

#### Scenario: A user views the credentials form with credentials stored

- **GIVEN** a tenant has a stored SolarEdge API key and Energa password
- **WHEN** that user loads the credentials page
- **THEN** the response contains no occurrence of either decrypted value
- **AND** the form indicates that a credential is stored for each service

#### Scenario: The user submits the form with the fields blank

- **WHEN** the user submits the credentials form with both credential fields empty
- **THEN** both stored credentials are unchanged and remain decryptable for synchronisation
- **AND** no credential is cleared

#### Scenario: The user replaces one credential

- **WHEN** the user submits a new value for one service and leaves the other blank
- **THEN** the supplied value replaces that service's stored credential and the other is unchanged

#### Scenario: The user clears a credential deliberately

- **WHEN** the user submits a form that explicitly requests removal of a stored credential
- **THEN** the credential is deleted rather than replaced with an empty string

### Requirement: Demonstration mode does not bypass authentication

A tenant in demonstration mode SHALL authenticate with one configured credential pair, compared in
the same way as any other account. The application SHALL NOT accept an arbitrary password for a
demonstration tenant, and the demonstration credential SHALL be supplied through configuration rather
than embedded in source.

#### Scenario: A demonstration tenant signs in with its configured credential

- **GIVEN** the demonstration credential is configured
- **WHEN** a user signs in with that login and that password
- **THEN** authentication succeeds

#### Scenario: A demonstration tenant is probed with other passwords

- **GIVEN** the demonstration tenant exists
- **WHEN** a sign-in is attempted with any password other than the configured one
- **THEN** authentication fails

#### Scenario: The demonstration credential is not in the source

- **WHEN** the source tree is searched for the demonstration password
- **THEN** no literal demonstration password appears outside the example configuration placeholder

### Requirement: Credential decryption is not performed incidentally

Decrypting a stored credential SHALL be an explicit operation requested by code that needs the
plaintext for synchronisation. Constructing a model, rendering a page, or serialising an object SHALL
NOT decrypt any credential.

#### Scenario: A page renders without decrypting

- **WHEN** any page is rendered that does not need a credential's plaintext
- **THEN** no credential decryption is performed during that request

#### Scenario: Decryption is cached within one operation

- **GIVEN** an operation needs the same credential more than once
- **WHEN** it runs
- **THEN** the key derivation and decryption are performed at most once per operation, because
  derivation is deliberately expensive

### Requirement: Sensitive values do not reach logs or error output

Values read from a user's meter, credential values, session tokens and password-reset tokens SHALL
NOT be written to logs, standard output, or an error response. Diagnostic logging SHALL record enough
to identify what happened without recording the value.

#### Scenario: A scrape fails

- **WHEN** a meter read raises an exception
- **THEN** the log records the failure and the request context
- **AND** the log contains no meter reading, credential, session token or reset token

#### Scenario: Debug output is enabled

- **GIVEN** the application is running with debug logging enabled
- **WHEN** the ingest path executes
- **THEN** no meter reading or credential value is printed to standard output

#### Scenario: An unexpected exception reaches the error page

- **WHEN** an unhandled exception occurs while handling a request
- **THEN** the rendered error page and the log for that request contain no credential, token or
  meter reading, and identify the failure by type and location only

### Requirement: Session cookies are issued with restrictive attributes

Session cookies SHALL be issued with the `Secure` attribute and with `SameSite` set to a value that
does not permit cross-site submission. These attributes SHALL be configurable so a plain-HTTP local
development run can disable `Secure` without weakening production.

#### Scenario: A production deployment sets a session cookie

- **GIVEN** the application is configured for a TLS-terminating deployment
- **WHEN** a session is created
- **THEN** the cookie carries the `Secure` attribute and a `SameSite` value of `Lax` or stricter

#### Scenario: A local HTTP development run

- **GIVEN** the application is configured for plain HTTP on localhost
- **WHEN** a session is created
- **THEN** `Secure` may be disabled by configuration, and the development documentation says so
  explicitly so the exception is never applied to production silently
