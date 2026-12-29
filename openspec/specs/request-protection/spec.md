# request-protection Specification

## Purpose

Defines the protections that stop an unauthenticated or cross-origin actor from causing state change,
destroying data, or guessing credentials against the paiku application.

## Requirements

### Requirement: State-changing requests require a valid request token

Every request that creates, modifies or deletes state SHALL carry a token bound to the session that
proves the request originated from the application. A request without a valid token SHALL be rejected
before any handler logic runs and before any data is read or written. Every form in the application
SHALL emit the token.

#### Scenario: A form is submitted normally

- **WHEN** a user submits one of the application's forms from a page the application rendered
- **THEN** the request carries the session's token and the handler runs

#### Scenario: A cross-origin form submission is blocked

- **GIVEN** a page on another origin containing a form that posts to a paiku state-changing endpoint
- **WHEN** a signed-in user's browser submits it
- **THEN** the request is rejected with a client error
- **AND** no row is created, modified or deleted

#### Scenario: A handler that changes state runs no logic without a token

- **GIVEN** a state-changing endpoint
- **WHEN** a request reaches it without a valid token
- **THEN** the handler body did not execute, verified by asserting no data-layer call was made

#### Scenario: A token is replayed after its expiry

- **GIVEN** a token was issued and the token lifetime has elapsed
- **WHEN** that token is submitted
- **THEN** the request is rejected

#### Scenario: Every form carries the field

- **WHEN** every template containing a state-changing form is inspected
- **THEN** each such form contains the token field, asserted by a test that would fail on a new form
  added without one

### Requirement: Data-destroying actions are not reachable by a method that carries no token

Any operation that deletes, disables, enables, resynchronises or cancels SHALL be reachable only by a
method that requires a token. Requesting such an operation with a method that does not require one
SHALL be refused without performing the operation.

#### Scenario: A destructive link is followed

- **GIVEN** a URL for a destructive action
- **WHEN** a browser requests it with `GET`, as an image tag, a prefetch or a link would
- **THEN** the response is a method-not-allowed error and nothing is changed

#### Scenario: The same action performed correctly

- **WHEN** the action is requested by the approved method with a valid token
- **THEN** it performs the operation

#### Scenario: A prefetch does not cause damage

- **GIVEN** a browser that prefetches links
- **WHEN** it prefetches every destructive-action URL on a page
- **THEN** no data is changed

### Requirement: Authentication endpoints resist automated guessing

Login, registration and password-reset initiation SHALL be rate limited per source address and per
account. Exceeding a limit SHALL be refused with a clear message and SHALL NOT disclose whether the
account exists.

#### Scenario: Repeated login attempts for one account

- **GIVEN** a valid account
- **WHEN** more login attempts than the limit are made for that account from one address within the
  window
- **THEN** further attempts are refused with a message naming the limit
- **AND** the message does not state whether the account or the password was wrong

#### Scenario: Repeated attempts spread across addresses

- **GIVEN** one account
- **WHEN** attempts are made against it from several addresses
- **THEN** the per-account limit eventually refuses them regardless of address

#### Scenario: Registration cannot flood mail

- **GIVEN** the registration endpoint sends a confirmation email
- **WHEN** more registrations than the limit are submitted from one address within the window
- **THEN** further submissions are refused before any email is sent

#### Scenario: A human is not locked out at normal rates

- **WHEN** a user fails a password a few times and then types it correctly
- **THEN** the successful attempt is accepted, because the limit is above ordinary human error rates

### Requirement: Error pages cannot be selected by the caller

An error page SHALL be rendered only for error codes the application defines, chosen by the
application. The template to render SHALL NOT be derived from a request value, and the response status
SHALL NOT be determined by a request value.

#### Scenario: An arbitrary error code is requested

- **GIVEN** the error route
- **WHEN** a caller requests an error code the application does not define
- **THEN** the response is a not-found error
- **AND** no template named after the requested value is loaded

#### Scenario: A traversal attempt is requested

- **WHEN** a caller requests an error code containing path separators
- **THEN** the response is refused and no file outside the error template directory is read

### Requirement: Proxy trust is bounded and explicit

The application SHALL trust forwarded scheme, host and client-address headers from exactly the
configured number of proxy hops, and no more. The configured value SHALL default to the behaviour
correct for a directly proxied deployment, and the documentation SHALL state that it must equal the
number of proxies in front of the application.

#### Scenario: A single proxy is in front

- **GIVEN** the trusted hop count is 1
- **WHEN** a request arrives through one proxy carrying forwarded headers
- **THEN** the application uses the forwarded scheme and host

#### Scenario: A forged header reaches the application directly

- **GIVEN** a request that did not pass through the trusted proxy carries a forwarded client address
- **WHEN** the application processes it
- **THEN** the client address is not taken from the forged header

#### Scenario: The deployment adds a tunnel in front of the proxy

- **GIVEN** the trusted hop count is configured to 2
- **WHEN** a request arrives through the tunnel and the proxy
- **THEN** the application derives the client address from the last two entries of the forwarded
  chain, discarding any entries a caller appended
