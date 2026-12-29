# log-collection Specification

## Purpose

Defines where the application's logs are collected from, which service receives them, how a log
line becomes a field that can be queried, and how long the collected logs are kept.

## Requirements

### Requirement: Logs from every component are collected in one place

The application, the proxy and the database SHALL have their logs collected into a single
searchable store, so that a question about a failure can be answered across components rather than
by searching a log file on the server.

#### Scenario: A failure spans components

- **WHEN** a request fails and the cause is in the database or the proxy
- **THEN** the application, proxy and database logs for that period are queryable in the same store
- **AND** the query is not restricted to one host's filesystem

#### Scenario: A component produces no logs

- **WHEN** a component that is expected to log has produced no logs
- **THEN** the store records that the component is being collected from
- **AND** an absent source is distinguishable from a source that stopped reporting

### Requirement: Log lines are queryable by field, not only as text

A collected log line SHALL be stored with its timestamp, level, source component and message as
separate queryable fields, so that a query can select by level and time range without matching on
message text.

#### Scenario: Selecting errors in a window

- **WHEN** an operator queries for errors in a given time window
- **THEN** the query selects on the level and timestamp fields
- **AND** does not require matching a substring of the message

#### Scenario: Selecting by component

- **WHEN** an operator queries for records from one component
- **THEN** the component is a field on every record
- **AND** records from other components are excluded by selecting it

#### Scenario: An existing log line is collected

- **WHEN** a log line in the application's current format is collected
- **THEN** its timestamp, level, logger name and message are separated into fields
- **AND** no information present in the line is discarded

### Requirement: No credential is committed in the collection configuration

The committed log-collection configuration SHALL contain no credential and no reference to a
destination the project has retired. The destination's credentials SHALL be read from the
environment.

#### Scenario: A credential is committed

- **WHEN** the committed collection configuration contains a credential
- **THEN** a check fails naming the file and the key
- **AND** the credential is not treated as configuration

#### Scenario: A retired destination is referenced

- **WHEN** the committed collection configuration names a destination the project has retired
- **THEN** a check fails naming the file and the reference
- **AND** a token is not reused as a name for a source, transform or sink

#### Scenario: The check runs

- **WHEN** the check runs on the committed tree
- **THEN** it passes
- **AND** it fails when a credential or a retired reference is introduced

### Requirement: Collection survives a restart of any single component

Collection SHALL continue to function after the collector or the store is restarted, and queued
records SHALL be delivered once the destination is available again, so that a store outage does not
silently end logging.

#### Scenario: The store is unavailable

- **WHEN** the store is unavailable and records are produced
- **THEN** the collector retains them
- **AND** delivers them once the store is available again

#### Scenario: The collector restarts

- **WHEN** the collector is restarted
- **THEN** it resumes reading its sources
- **AND** does not re-deliver records it has already delivered

#### Scenario: The store restarts with an existing volume

- **WHEN** the store is restarted with its persistent volume attached
- **THEN** previously collected records are still present
- **AND** collection continues into the same store

### Requirement: Retention is declared and bounded

The store SHALL discard records older than a declared retention period, and the period SHALL be
declared where the store is defined rather than left to its default.

#### Scenario: Records age out

- **WHEN** a record is older than the declared retention period
- **THEN** the store no longer holds it

#### Scenario: Retention is not declared

- **WHEN** a check runs and the store's retention period is not declared
- **THEN** the check fails, rather than accepting a vendor default the project did not choose
