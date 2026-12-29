# service-topology Specification

## Purpose

Defines that the install location, the application socket, the upstream address and the certificate
locations are each declared once and substituted into the service, application-server, proxy and
schedule configuration, so that no committed file carries a hostname or path specific to one machine.

## Requirements

### Requirement: No committed deployment file carries a host-specific path or hostname

Every deployment artefact that names a filesystem location, a socket, an address or a hostname SHALL
obtain that value from configuration substituted at install time, or from a documented default with a
single owner. A check SHALL fail if a machine-specific path or the retired hostname appears in any
committed deployment artefact.

#### Scenario: The retired hostname appears in a deployment file

- **GIVEN** a deployment file containing the retired public hostname
- **WHEN** the host-independence check runs
- **THEN** it fails and names the file and the line

#### Scenario: An install path appears in a deployment file

- **GIVEN** a deployment file containing an absolute path to one particular installation
- **WHEN** the host-independence check runs
- **THEN** it fails and names the file and the line

#### Scenario: A deployment file is regenerated at a different location

- **GIVEN** the same install procedure is run at a second location
- **WHEN** the generated artefacts are compared between the two installations
- **THEN** they differ only in the substituted location, and are otherwise identical

### Requirement: The application socket has a single owner

The location and permissions of the application server's socket SHALL be declared in exactly one place,
and every other artefact that needs to reach it SHALL read that one place. A deployment in which a
proxy is configured to reach a different socket path from the one the application server creates SHALL
not be constructible.

#### Scenario: A proxy is generated for a fresh install

- **GIVEN** the install procedure runs and generates both the application-server configuration and the
  proxy configuration
- **WHEN** the two are compared
- **THEN** the upstream address in the proxy configuration matches the socket the application-server
  configuration creates

#### Scenario: The socket path is changed

- **WHEN** the declared socket path is changed in the single owning location
- **THEN** regenerating the artefacts updates the proxy upstream too, with no second edit required

#### Scenario: The generated artefacts are checked

- **WHEN** a check compares the socket path in the generated application-server configuration against
  the upstream in the generated proxy configuration
- **THEN** it fails if they differ

### Requirement: The proxy's upstream address is configurable

The proxy SHALL be generated with the upstream address taken from configuration rather than hardcoded,
so the same proxy template serves a socket-based upstream and a port-based upstream.

#### Scenario: A port-based upstream is used

- **GIVEN** the upstream address is configured as a loopback port
- **WHEN** the proxy configuration is generated
- **THEN** it proxies to that address

#### Scenario: A socket-based upstream is used

- **GIVEN** the upstream address is configured as a socket path
- **WHEN** the proxy configuration is generated
- **THEN** it proxies to that socket

### Requirement: Certificate locations are declared once

Where a deployment terminates TLS at the proxy, the certificate and key locations SHALL be declared
once and substituted into the generated proxy configuration. Where TLS is terminated before the proxy,
the generated configuration SHALL contain no certificate directive at all.

#### Scenario: A direct-TLS deployment

- **GIVEN** a certificate path is configured
- **WHEN** the proxy configuration is generated
- **THEN** it references exactly those certificate and key paths

#### Scenario: A tunnel-origin deployment

- **GIVEN** TLS is terminated before the proxy
- **WHEN** the proxy configuration is generated
- **THEN** it contains no certificate or key directive, so a missing certificate cannot fail the start

### Requirement: The installation runs to completion on a clean machine

The top-level install procedure SHALL run every initialisation step it is responsible for and SHALL exit
zero when they succeed. It SHALL be safe to run again, skipping work already recorded as complete. A
first run on a clean machine SHALL result in a running application without needing a second
invocation.

#### Scenario: A clean first run

- **GIVEN** a machine with no prior installation
- **WHEN** the install procedure is run once
- **THEN** it exits zero and the application, its environment and its database initialisation have all
  been performed

#### Scenario: A second run

- **WHEN** the install procedure is run again
- **THEN** it exits zero and skips the steps already recorded as complete rather than recreating them

#### Scenario: A step fails

- **GIVEN** an initialisation step fails
- **WHEN** the install procedure runs
- **THEN** it exits non-zero, reports which step failed, and does not record later steps as complete

#### Scenario: The Python version gate is checked

- **GIVEN** the install procedure declares one supported Python version
- **WHEN** the gate inspects the available interpreter and the version the procedure installs
- **THEN** the two agree, verified by a check that reads both from the procedure

#### Scenario: A supported interpreter is absent

- **GIVEN** the declared Python version is not available
- **WHEN** the install procedure runs
- **THEN** it reports the required version and stops, rather than installing a different one
