# deployment-configuration Specification

## Purpose

Defines the deployment's public identity — scheme, host and port — as a single configured fact that
every absolute URL the application emits derives from, and the refusal to serve when that
configuration is missing or contradicts the deployment's own topology.

## Requirements

### Requirement: The public identity is declared once in configuration

The application SHALL read its public URL from configuration. That configuration SHALL be the source
for every absolute URL the application generates, including password-reset links, email-confirmation
links and any link rendered for a recipient outside the application's own origin.

#### Scenario: A password-reset email is sent

- **GIVEN** the public URL is configured as a named host
- **WHEN** a password reset is requested
- **THEN** the link in the email begins with that host
- **AND** it does not contain the application's loopback address, its internal hostname, or any port
  the application happens to listen on locally

#### Scenario: A confirmation email is sent

- **GIVEN** the public URL is configured as a named host
- **WHEN** an account confirmation email is sent
- **THEN** the link in the email begins with that host

#### Scenario: The public URL is not configured

- **GIVEN** the public URL is unset
- **WHEN** any absolute URL is generated
- **THEN** it is derived from the incoming request, so a local run still works
- **AND** a warning naming the unset setting is logged

#### Scenario: The request carries a forged host header

- **GIVEN** the public URL is configured
- **WHEN** a request arrives with a forged host header and triggers a reset email
- **THEN** the link in the email uses the configured public URL and not the forged header, so a
  caller cannot redirect a recipient to a host they control

### Requirement: The public URL is normalised and absolute

A configured public URL SHALL be normalised before use: it SHALL carry a scheme, SHALL carry no path
component, and SHALL carry no trailing slash. A value that violates any of these SHALL be rejected
rather than silently corrected into a malformed link.

#### Scenario: A trailing slash is supplied

- **GIVEN** the configured public URL ends with a slash
- **WHEN** an absolute URL is generated
- **THEN** the result contains exactly one slash between host and path, not two

#### Scenario: A path component is supplied

- **GIVEN** the configured public URL carries a path
- **WHEN** the configuration is validated
- **THEN** it is rejected and the message names the setting and the reason

#### Scenario: A relative value is supplied

- **GIVEN** the configured public URL has no scheme
- **WHEN** the configuration is validated
- **THEN** it is rejected and the message names the setting and the reason

### Requirement: Contradictory configuration is refused at startup

The application SHALL validate its configuration before serving and SHALL refuse to start, naming the
setting, when configuration is missing, malformed, or contradicts the deployment's declared topology.
It SHALL refuse at least when: a required setting is absent; the public URL is not absolute; the
public URL is not HTTPS while the deployment declares that TLS is terminated before the application;
the trusted forwarded-header depth does not match the declared number of proxies; or the deployment is
marked as production while debug mode is enabled.

#### Scenario: A production deployment has debug enabled

- **GIVEN** the deployment is marked as production
- **WHEN** debug mode is also enabled
- **THEN** the application refuses to start and the message names both the production marker and the
  debug setting

#### Scenario: A tunnel deployment has an HTTP public URL

- **GIVEN** the deployment declares that TLS is terminated before the application
- **WHEN** the configured public URL uses HTTP
- **THEN** the application refuses to start and explains that the public URL would downgrade the
  connection

#### Scenario: The trusted depth does not match the topology

- **GIVEN** the deployment declares two proxies in front of the application
- **WHEN** the configured trusted forwarded-header depth is 1
- **THEN** the application refuses to start and states the expected depth

#### Scenario: A required setting is missing

- **WHEN** a required setting is absent
- **THEN** the application refuses to start with a message naming that setting, rather than raising an
  attribute or import error part-way through startup

#### Scenario: A valid configuration

- **GIVEN** every setting satisfies its rule
- **WHEN** the application starts
- **THEN** it starts and logs no configuration warning

### Requirement: Configuration is documented for each supported deployment shape

The repository SHALL document, for each supported deployment shape, the complete set of configuration
values it requires, with a working example. It SHALL state, per shape, how many proxies sit in front
of the application and therefore what the trusted forwarded-header depth must be, and what firewall
rule makes trusting those headers safe. The documentation SHALL state which values the application
derives from the incoming request and which it takes from configuration.

#### Scenario: An operator deploys behind a TLS-terminating tunnel

- **WHEN** an operator reads the deployment documentation for a tunnel deployment
- **THEN** it gives the public URL, the proxy count, the matching trusted depth, and the firewall rule
  as a complete example

#### Scenario: An operator deploys with direct TLS termination

- **WHEN** an operator reads the deployment documentation for a direct-TLS deployment
- **THEN** it gives the same set of values for that shape, and states which differ

#### Scenario: The documentation is checked against the code

- **WHEN** every configuration key named in the deployment documentation is compared against the keys
  the application actually reads
- **THEN** each documented key exists in the application and each key the application requires is
  documented
