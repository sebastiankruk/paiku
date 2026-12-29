# orchestrated-runtime Specification

## Purpose

Defines how the application, its database and its background ingest are declared as separate
supervised services, and how every initialisation step runs at start-up in a declared order, exactly
once, idempotently.

## Requirements

### Requirement: Each component is a separate declared service

The application, the database and the background ingest SHALL each be declared as a separate service
with its own health check. A service SHALL declare which services must be healthy before it starts. The
database SHALL be the only service that persists state beyond a restart.

#### Scenario: The database is not ready

- **GIVEN** the database is still starting
- **WHEN** the application service starts
- **THEN** it waits rather than failing, and reports that it is waiting for the database

#### Scenario: The database never becomes ready

- **WHEN** the application waits past its bounded timeout for the database
- **THEN** it exits non-zero with a message naming the database as the dependency it could not reach

#### Scenario: A service is unhealthy

- **WHEN** a declared health check fails
- **THEN** the orchestration reports that service as unhealthy rather than as running

#### Scenario: A restart preserves state

- **WHEN** the database service is restarted
- **THEN** its data is still present, and the application's session state is still present because it
  lives in a declared volume rather than in the container's writable layer

### Requirement: Start-up performs initialisation in a declared order, exactly once, idempotently

Start-up SHALL wait for the database, apply schema migrations, apply the database functions, views and
grants in an explicitly declared order, seed reference data, and then serve. Each step SHALL be
individually safe to run again. The declared order SHALL be a list rather than a directory traversal,
and a check SHALL fail if any item's dependencies appear after it.

#### Scenario: A function depends on another function

- **GIVEN** one database function calls another
- **WHEN** the declared order is checked
- **THEN** it fails if the called function appears later in the order than the caller

#### Scenario: Start-up runs twice

- **WHEN** the application container is restarted
- **THEN** the second start-up succeeds, because every step is safe to run again
- **AND** it does not re-apply work already recorded as complete

#### Scenario: A step fails

- **WHEN** one initialisation step fails
- **THEN** start-up stops at that step, exits non-zero, and names the step
- **AND** no later step is attempted and no later step is recorded as complete

#### Scenario: A non-idempotent statement is introduced

- **GIVEN** a database function or view file that fails when applied to a schema that already has it
- **WHEN** start-up runs a second time
- **THEN** it fails, and the message names the file, so the defect is attributed rather than reported
  as a generic initialisation failure

#### Scenario: The declared order covers every artefact

- **WHEN** the declared order is compared against the files present under the database directory
- **THEN** it fails if any file is absent from the order, so a new function cannot be forgotten

### Requirement: The database schema is created by migrations and matches the models

The application SHALL create its schema through migrations, and the schema at the migration head SHALL
be equivalent to the schema declared by the models. A table the models declare SHALL have a migration
creating it, and a schema the models reference SHALL exist. A check SHALL create a fresh database,
applies every migration, compares the resulting schema against the models, and fails on any difference.

#### Scenario: A model declares a table with no migration

- **GIVEN** a model declares a table that no migration creates
- **WHEN** the schema check runs against a fresh database
- **THEN** it fails and names the table

#### Scenario: The energy storage daily table exists in production but not in any migration

- **GIVEN** the production database contains a table created at application start-up rather than by a
  migration
- **WHEN** the migration set is reconciled
- **THEN** a migration exists that creates it, so a fresh container build produces the same schema as
  the existing installation

#### Scenario: A schema name disagrees between the migration and the models

- **GIVEN** an initialisation script creates one schema name while the models reference another
- **WHEN** the schema check runs
- **THEN** it fails and names both names, because the disagreement is invisible until a query fails

### Requirement: The background ingest is supervised and bounded

The background ingest SHALL run as a service that performs one ingest cycle and exits, with the
orchestration restarting it on a schedule. It SHALL NOT run an unbounded internal loop. A cycle SHALL
report what it did, and a cycle that fails SHALL exit non-zero so the restart is visible.

#### Scenario: A cycle completes

- **WHEN** the ingest service starts
- **THEN** it performs one cycle, reports the cycle's outcome, and exits zero

#### Scenario: A cycle fails

- **WHEN** the ingest cycle raises
- **THEN** the service exits non-zero and the failure is visible in the service's status rather than
  being swallowed by a loop that continues

#### Scenario: A cycle hangs

- **WHEN** a scrape hangs past its deadline
- **THEN** the cycle is terminated at its deadline and the service exits, so the orchestrator can
  restart it, rather than the service appearing healthy while making no progress

#### Scenario: Two ingest cycles overlap

- **GIVEN** a cycle is still running when the next is due
- **THEN** the second does not start until the first has exited

#### Scenario: The ingest is not duplicated by the container

- **WHEN** the application container restarts
- **THEN** no ingest loop is started inside the application process, because the ingest is a separate
  service

### Requirement: The database is backed up on a schedule and can be restored

The deployment SHALL include a scheduled backup that writes a compressed, verifiable copy of the
database to a declared location with a declared retention count, and SHALL document a restore
procedure. A backup SHALL be verified as restorable rather than merely as having been written.

#### Scenario: A backup runs

- **WHEN** the backup schedule fires
- **THEN** a compressed dump is written, its integrity is checked, and the backup is reported with its
  size and age

#### Scenario: Retention is enforced

- **WHEN** more backups exist than the retention count
- **THEN** the oldest are removed, and the number retained matches the declared count

#### Scenario: A backup cannot be verified

- **WHEN** a written backup fails its integrity check
- **THEN** it is not counted as a successful backup and the failure is reported

#### Scenario: A restore is performed

- **WHEN** the documented restore procedure is followed against a backup
- **THEN** the restored database passes the same row-count and integrity checks used to verify a
  migration copy
