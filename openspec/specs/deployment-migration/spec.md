# deployment-migration Specification

## Purpose

Defines how an existing bare-metal installation is moved to containers with its data intact, with the
move verified at each gate and with a rollback that does not require re-importing data.

## Requirements

### Requirement: The migration is gated, with verification at each gate

Migrating a running installation to containers SHALL proceed through ordered gates, and each gate SHALL
be verified before the next is attempted. Quiescing the ingest SHALL precede taking the copy. Copy
verification SHALL precede starting the new stack. Output comparison SHALL precede switching the
public hostname. The old deployment SHALL NOT be decommissioned until the new stack has produced
correct output for a declared observation period.

#### Scenario: The ingest is still running when the copy is about to be taken

- **GIVEN** a sync is in progress on the old deployment
- **WHEN** the migration reaches the copy step
- **THEN** it stops and reports that the ingest is not quiesced, rather than copying a moving target

#### Scenario: The copy is verified

- **WHEN** the database copy is taken
- **THEN** the migration verifies it by comparing row counts for every table and a checksum of the
  most recent derived-energy day against the source
- **AND** it does not proceed if any count or the checksum differs

#### Scenario: The new stack's output is compared

- **WHEN** the new stack is running against the copy
- **THEN** the migration compares its dashboard figures, its bill estimates and its last full day for
  the same date range against the old deployment's
- **AND** it does not switch the hostname if they differ

#### Scenario: The observation period is not met

- **WHEN** the new stack has not yet produced correct output for the declared observation period
- **THEN** the old deployment is left decommissioned-but-retained, and the migration is not marked
  complete

### Requirement: Rollback does not require re-importing data

Until the migration is declared complete, the previous deployment SHALL remain available to return to
without any data being re-imported or re-synchronised. Switching back SHALL be possible while the
previous deployment's database remains untouched.

#### Scenario: A defect appears after cutover

- **WHEN** a defect is found in the new stack after the public hostname has been switched
- **THEN** returning to the previous deployment is a hostname change and a start of the previous
  services, with no data operation

#### Scenario: The previous deployment's data is preserved

- **GIVEN** the new stack has been ingesting into its own database since cutover
- **WHEN** the previous deployment is inspected before decommissioning
- **THEN** its database is unchanged, because the cutover moved the public hostname rather than
  modifying the old installation

#### Scenario: Rollback after the old deployment is decommissioned

- **WHEN** the previous deployment has been decommissioned and a rollback is then needed
- **THEN** the cost of rolling back is stated explicitly in the runbook, including how much data would
  need to be re-synchronised, so the decision is made with that information rather than discovered

### Requirement: The migration runbook is executable as written

The migration SHALL be documented as a runbook whose steps name the exact commands, the expected output
at each step, and the condition that permits the next step. Each verification step SHALL be a command a
reader can run rather than a judgement they must make. The runbook SHALL be rehearsed against a copy
before it is used against the live installation.

#### Scenario: A step's expected output is documented

- **WHEN** a reader reaches any step of the runbook
- **THEN** that step states the command, what a successful result looks like, and what to do if it
  does not match

#### Scenario: The runbook is rehearsed

- **WHEN** the runbook is exercised end to end against a copy of a production-shaped database in a
  non-production environment
- **THEN** every step produces its documented output without the operator improvising

#### Scenario: The runbook names a command that does not exist

- **WHEN** a check resolves every command named in the runbook
- **THEN** it fails and names the command that does not exist

### Requirement: The migration does not silently change what the application computes

The migration SHALL NOT change the application's calculations, and a migration that must change a
schema to reconcile it with the models SHALL preserve the existing data and be verified against the
existing installation before cutover.

#### Scenario: A schema name is reconciled

- **WHEN** an initialisation script and the models disagree about a schema name and the migration
  reconciles it
- **THEN** the reconciliation preserves every row and is applied to a copy first, with row counts
  compared before and after

#### Scenario: The reconciled deployment computes the same figures

- **WHEN** the reconciled deployment is compared against the pre-migration installation for the same
  date range
- **THEN** its dashboard figures, bill estimates and storage figures match

#### Scenario: A migration is proposed that alters a calculation

- **GIVEN** a migration that would change how a value is derived
- **WHEN** it is proposed
- **THEN** it is refused as part of this migration, because a cutover that also changes the arithmetic
  cannot be verified by comparing the two systems' output
