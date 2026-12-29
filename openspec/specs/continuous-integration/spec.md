# continuous-integration Specification

## Purpose

Defines that every check runs in continuous integration as a named job, that a failure says which kind
of problem it is, and that the coverage measure cannot be traded away.

## Requirements

### Requirement: Each check runs as its own named job

Every check SHALL run as a separate job with a name that says what it checks. A failure SHALL identify
its job rather than requiring a reader to infer the failure's kind from a log. Checks that cannot fail
independently — an install-only job, or a job whose every step is `continue-on-error` — SHALL NOT be
counted as a gate.

#### Scenario: A check fails

- **WHEN** one check fails
- **THEN** the failing job's name identifies what it checks, without reading the job's log

#### Scenario: A non-blocking job is presented as a gate

- **GIVEN** a job whose steps do not fail the workflow
- **WHEN** the workflow definition is inspected
- **THEN** it is not counted among the gates, so a red-looking job cannot be mistaken for one that
      protects anything

### Requirement: The pipeline runs the project's own declared checks

The pipeline SHALL invoke the same shared description of checks that the local command invokes, rather
than restating them. A check SHALL NOT be specified twice.

#### Scenario: A check exists only in the pipeline

- **GIVEN** a pipeline step with no counterpart in the shared description
- **WHEN** the comparison runs
- **THEN** it fails, naming the step, so the pipeline cannot quietly acquire a check the developer cannot
      run

#### Scenario: Superseded runs are cancelled

- **WHEN** a new commit is pushed to a branch that already has a run in progress
- **THEN** the superseded run is cancelled, so a queue of identical runs does not form

#### Scenario: Superseded release runs are not cancelled

- **WHEN** a new commit arrives while a release run is in progress
- **THEN** the release run continues, because cancelling a job that may already have created a tag is
      worse than waiting

### Requirement: Coverage can only improve

The measured coverage SHALL be stored, and a check SHALL fail if it has decreased against the stored
value. The stored value SHALL be raised deliberately and SHALL never be lowered. Coverage SHALL be
reported as a floor rather than pursued as a target.

#### Scenario: Coverage decreases

- **WHEN** a change reduces measured coverage
- **THEN** the check fails and reports the previous and current values

#### Scenario: The stored value is lowered

- **WHEN** the stored coverage value is edited downwards
- **THEN** a check fails, so lowering it requires an explicit act with a visible consequence rather than
      passing silently

#### Scenario: Coverage increases

- **WHEN** a change increases measured coverage
- **THEN** the check passes and the stored value can be raised to match

### Requirement: The suite's state and reports are published

A run SHALL publish its reports as artefacts with a declared retention, so a failure can be investigated
after the fact without reproducing it.

#### Scenario: A run fails

- **WHEN** the suite fails
- **THEN** the reports, the end-to-end screenshots and the captured logs are attached to the run

#### Scenario: Reports are retained

- **WHEN** a run succeeds
- **THEN** its reports are retained for a declared number of days

### Requirement: Every check the project claims is green actually is

A check SHALL NOT be excluded from continuous integration on the basis that it is inconvenient. Where a
check is knowingly lenient, the leniency SHALL be explicit in the check's definition and stated as a
known gap, rather than implemented as a step that cannot fail.

#### Scenario: A check is lenient

- **WHEN** a check is configured not to fail the workflow
- **THEN** its definition says so and names what is not being enforced

#### Scenario: A lenient check hides a defect

- **GIVEN** a lenient check that would fail if it were strict
- **WHEN** a test asserts which checks are strict
- **THEN** it reports the lenient one, so the gap is visible rather than assumed
