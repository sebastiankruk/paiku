# test-infrastructure Specification

## Purpose

Defines the properties the test harness must have for the suite's results to be worth anything:
deterministic, self-provisioning, isolated from the network and the wall clock, and identical whether run
locally or by continuous integration.

## Requirements

### Requirement: The application can be loaded and configured in a clean checkout

Loading the application SHALL NOT require a file that version control excludes, and SHALL NOT require a
hand-generated configuration file. A clean checkout SHALL be sufficient to construct the application with
a test configuration. An optional feature whose backing file is absent SHALL report itself as not
configured rather than preventing the application from loading.

#### Scenario: A clean checkout is loaded

- **WHEN** the application package is imported in a fresh clone
- **THEN** it imports without error, with no development or production configuration file present

#### Scenario: An optional feature's file is absent

- **GIVEN** the dashboard-embedding feature is not configured and its backing file does not exist
- **WHEN** the application loads
- **THEN** the application loads and the feature reports itself as not configured

#### Scenario: The application is not started in debug mode by accident

- **WHEN** a production-marked configuration is combined with debug mode
- **THEN** the application refuses to start, and a test configuration can be constructed with debug mode
  set without a production marker

### Requirement: Tests run against a real database engine

Integration and end-to-end tests SHALL run against PostgreSQL. The harness SHALL provision the database
it uses, create a database per run, and remove it afterwards. No test SHALL substitute a different engine
for the queries under test.

#### Scenario: A run provisions its database

- **WHEN** a test run begins
- **THEN** a dedicated database is created for that run and reported as created

#### Scenario: A run cleans up

- **WHEN** a test run ends
- **THEN** its database is removed, and a subsequent run starts with an empty database

#### Scenario: Two runs are independent

- **WHEN** two runs execute in sequence
- **THEN** a test whose result depends on prior state fails if it was designed to detect exactly that,
      proving the runs do not share state

#### Scenario: The engine is PostgreSQL

- **WHEN** an integration test reports the database engine it connected to
- **THEN** it reports PostgreSQL, and the suite fails rather than continuing if it is not

### Requirement: The database objects load in a declared order and repeatedly

The database functions, views and grants SHALL load in an explicitly declared order, and loading them
into a database that already has them SHALL succeed. A check SHALL fail if any object is absent from the
declared order or if an object's declared position contradicts a dependency between objects.

#### Scenario: Objects load into an empty database

- **WHEN** the declared order is applied to a fresh database
- **THEN** every object is created

#### Scenario: Objects load a second time

- **WHEN** the declared order is applied again to the same database
- **THEN** it succeeds, with no object left in a state that blocks re-creation

#### Scenario: The order contradicts a dependency

- **GIVEN** one object calls another
- **WHEN** the declared order is checked
- **THEN** it fails and names the pair, so the ordering cannot silently regress

#### Scenario: A query references an object that does not exist

- **GIVEN** a query resource naming a database object
- **WHEN** a check resolves every object each query resource names against the definitions
- **THEN** it fails and names both the resource and the missing object

### Requirement: The schema from migrations matches the schema the models declare

Applying every migration to an empty database SHALL produce a schema equivalent to the one the models
declare. A table the models declare SHALL have a migration creating it, and a schema the models reference
SHALL exist. A check SHALL create a throwaway database, apply every migration, compare, and fail naming
any difference.

#### Scenario: A model declares a table with no migration

- **WHEN** the schema check runs
- **THEN** it fails and names the table

#### Scenario: A migration head is reached

- **WHEN** every migration is applied to an empty database
- **THEN** the resulting schema matches the models

### Requirement: Tests are deterministic and reach no network

No test SHALL depend on the wall clock, and no test SHALL make a network request. Time SHALL be
controllable by tests that depend on it, and the third-party clients SHALL be substitutable.

#### Scenario: A suite run at different times of day

- **WHEN** the suite runs at two different times of day
- **THEN** the results are identical

#### Scenario: An expiry boundary is tested

- **GIVEN** a test asserting on a token or period that expires after a declared duration
- **WHEN** the controlled time is advanced past that duration
- **THEN** the expiry is observed, without waiting for real time to pass

#### Scenario: The suite is run with no network

- **GIVEN** a machine with outbound network access blocked
- **WHEN** the suite runs
- **THEN** it passes, and any test that attempted a request fails loudly rather than skipping

#### Scenario: A test triggers synchronisation

- **WHEN** a test exercises the synchronisation path
- **THEN** the third-party client is the substituted one, verified by asserting the substitute was called
      and that the substituted call's result was used

#### Scenario: The third-party client fails

- **WHEN** the substituted client raises or returns a failure response
- **THEN** the failure is recorded as a synchronisation error against the tenant
- **AND** no unhandled exception escapes

#### Scenario: Sensitive values would be logged

- **WHEN** the synchronisation path executes with debug logging enabled
- **THEN** no meter reading, credential or token is written to the log output, asserted by capturing the
      log records

### Requirement: Fixtures are purpose-built and seeded

The harness SHALL provide small fixtures for tests that need an exact arrangement of rows, and a generated
multi-tenant multi-year dataset for tests that need volume. The generated dataset SHALL be produced with a
fixed seed so two runs produce identical data, and SHALL be generated rather than committed.

#### Scenario: A test needs two tenants

- **WHEN** a tenant-isolation test runs
- **THEN** the fixture contains exactly the tenants that test names, with no additional rows that could
      make the test pass for the wrong reason

#### Scenario: The generated dataset is reproducible

- **WHEN** the dataset is generated twice
- **THEN** the two results are identical

#### Scenario: The generated dataset has the required shape

- **WHEN** the dataset is generated
- **THEN** it contains the requested number of tenants spanning the requested date range, with both
      production and consumption data present, verified by assertion rather than by assumption

#### Scenario: The dataset is not committed

- **WHEN** the generated dataset's location is checked against version control
- **THEN** it is excluded, so a regenerated dataset never appears in a diff

### Requirement: Local and continuous-integration runs are the same checks

The repository SHALL contain one ordered description of every check. The local command and the
continuous-integration workflow SHALL both derive their checks from it, so a check cannot be added to one
and not the other.

#### Scenario: A check is added

- **WHEN** a check is added to the shared description
- **THEN** it runs both locally and in continuous integration, verified by a test that compares the
      shared description against the workflow's job list

#### Scenario: The two drift

- **GIVEN** a job exists in the workflow but not in the shared description, or the reverse
- **WHEN** the comparison test runs
- **THEN** it fails and names the difference

#### Scenario: Terse output mode

- **WHEN** the suite runs in terse mode
- **THEN** it performs the same checks in the same order with the same results
- **AND** it prints less, verified by a test asserting the human-mode banners are absent, so the
      suppression cannot silently disable a check
