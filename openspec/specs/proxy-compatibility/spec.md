# proxy-compatibility Specification

## Purpose

Defines that the application behaves correctly when TLS is terminated before it, so that moving
behind a reverse proxy or a tunnel changes where the connection ends without changing what the
application does.

## Requirements

### Requirement: Browser-issued requests do not depend on forwarded identity headers

Any URL the browser issues from a rendered page SHALL be either relative or derived from the configured
public identity. It SHALL NOT be assembled from the incoming request's scheme and host, because a front
proxy is not obliged to send those headers and a missing one silently produces a request the browser
cannot make.

#### Scenario: A page is served through a proxy that sends no host header

- **GIVEN** a front proxy that does not send a forwarded-host header
- **WHEN** a user loads a page containing a data chart
- **THEN** the browser requests the chart from the same origin as the page
- **AND** the chart renders, with no failed request in the browser console

#### Scenario: The scheme is terminated before the application

- **GIVEN** the client connects over HTTPS and the application receives plain HTTP
- **WHEN** a page containing a data chart is rendered
- **THEN** the chart request succeeds and is not blocked as mixed content

#### Scenario: A further proxy is inserted

- **GIVEN** a page already served through one proxy, now served through two
- **WHEN** a chart is rendered
- **THEN** it still loads, because the request does not depend on how many proxies were traversed

#### Scenario: The chart request is inspected

- **WHEN** the rendered page's chart request URL is inspected
- **THEN** it is root-relative, containing no scheme and no host

### Requirement: Forwarded headers are trusted to exactly the declared depth

The application SHALL trust forwarded scheme, host and client-address headers from exactly the
configured number of proxies and no more. The configured depth SHALL be validated against the
deployment's declared proxy count at startup, and the deployment documentation SHALL state the depth
for each supported shape together with the firewall rule that makes it safe.

#### Scenario: Two proxies in front of the application

- **GIVEN** the deployment declares two proxies and the trusted depth is configured to 2
- **WHEN** a request arrives carrying a forwarded chain
- **THEN** the application's view of the client address is the entry before the caller-appended value,
  and any extra entries a caller appended are discarded

#### Scenario: A caller appends to the forwarded chain

- **GIVEN** a client sends a request carrying its own forwarded header entries ahead of the real ones
- **WHEN** the application derives the client address
- **THEN** the attacker-supplied entries are discarded, because the trusted depth is counted from the
  proxy side

#### Scenario: The deployment's declared proxy count changes

- **WHEN** a tunnel is inserted in front of an existing proxy and the declared proxy count is updated
  to 2 without the trusted depth being updated with it
- **THEN** the application refuses to start and states the expected depth, so the mistake is found at
  boot rather than as a wrong client address in a log

### Requirement: The proxy does not redirect in a topology where it does not own the scheme

Where TLS is terminated before the proxy, the proxy SHALL NOT redirect plain HTTP requests to HTTPS.
Such a redirect, evaluated against the connection scheme rather than the forwarded scheme, produces a
redirect loop: the client is sent to HTTPS, the tunnel forwards it as plain HTTP again, and the proxy
redirects once more.

#### Scenario: A tunnel deployment receives a plain HTTP request

- **GIVEN** TLS is terminated at the tunnel and the proxy speaks plain HTTP to the application
- **WHEN** a request arrives over plain HTTP carrying a forwarded scheme of HTTPS
- **THEN** the proxy serves it without redirecting

#### Scenario: A redirect loop would occur

- **GIVEN** a proxy configured to redirect plain HTTP to HTTPS behind a TLS-terminating tunnel
- **WHEN** a request is followed through the redirect chain
- **THEN** the chain does not terminate, and a check that follows redirects detects this and fails

#### Scenario: A direct-TLS deployment still upgrades

- **GIVEN** TLS is terminated at the proxy
- **WHEN** a request arrives over plain HTTP
- **THEN** the proxy redirects it to HTTPS, because there the redirect is correct

### Requirement: A WSGI origin receives a tunnel origin configuration suited to it

The repository SHALL provide a documented origin configuration for the front proxy that disables
chunked transfer encoding toward the application server, because the application server is a WSGI
server, and that sets the host header the application observes to the public hostname.

#### Scenario: The tunnel forwards to the application server

- **GIVEN** the tunnel is configured with the origin settings the repository documents
- **WHEN** a request is proxied to the application server
- **THEN** the origin connection is not chunked, and the application observes the public hostname as
  the host

#### Scenario: The configuration is checked against the documented reference

- **GIVEN** the repository ships an origin configuration example
- **WHEN** a check confirms the two settings this requirement names are present, each with a comment
  explaining why
- **THEN** it passes, and fails if either is removed
