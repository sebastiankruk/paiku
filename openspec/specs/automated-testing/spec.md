# automated-testing Specification

## Purpose

Defines which behaviours are covered by automated tests, at which layer, and the standard each test must
meet so that a passing suite means something.

## Requirements

### Requirement: Every tier runs, and each tier's scope is stated

The suite SHALL have unit, integration, repository-invariant and end-to-end tiers. Each SHALL run, and
each SHALL be selectable individually. Slow tiers SHALL be marked so they can be deselected while
iterating, without that deselection being mistaken for a full pass.

#### Scenario: The unit tier runs

- **WHEN** the unit tier runs
- **THEN** it completes without a database and without a browser

#### Scenario: The integration tier runs

- **WHEN** the integration tier runs
- **THEN** it completes against the harness database

#### Scenario: The end-to-end tier is deselected

- **WHEN** the suite runs with the end-to-end tier deselected
- **THEN** it reports that the end-to-end tier was deselected rather than reporting a complete pass

#### Scenario: A tier is selected

- **WHEN** a single tier is selected
- **THEN** only that tier's tests run

### Requirement: Each defect identified during analysis has a test that fails against the current code

For each of the following, the suite SHALL contain a test that fails before its fix and passes after: a
bill or tariff belonging to another tenant being readable, writable or deletable; a synchronisation
triggered for another tenant; an order-dependent aggregate returning different results for the same rows
in a different physical order; a validity-window join failing to match a row whose window contains the
evaluated point; a hardcoded tenant identifier in a database function; a stored third-party credential
appearing in a response body; a state-changing request succeeding without a request token; a destructive
action succeeding when requested by a method that carries no token; an arbitrary error code selecting a
template; a forwarded client address being trusted from a request that did not pass the proxy; an
import-time failure caused by a missing optional file; an absolute URL built from a request header rather
than from configuration; and a chart URL that is absolute rather than relative.

#### Scenario: A fix is reverted

- **WHEN** a fix for one of the listed defects is reverted
- **THEN** the corresponding test fails, naming the defect

#### Scenario: The test is shown to be capable of failing

- **GIVEN** the current, unfixed behaviour
- **WHEN** the suite runs
- **THEN** these tests fail, which is what makes them a gate rather than decoration

### Requirement: Tests assert outcomes on identified objects, not row counts

A test SHALL assert which object was affected and how, rather than how many rows changed. Where a count
is the point of the assertion, the test SHALL state which rows it expects.

#### Scenario: A cross-tenant write is attempted

- **WHEN** a user attempts to modify an object belonging to another tenant
- **THEN** the test asserts that object is unchanged and that its owner is unchanged, rather than that
      some number of rows is unchanged

#### Scenario: A bulk operation is tested

- **WHEN** an operation affecting several objects is tested
- **THEN** the test names the objects it expects to be affected and the objects it expects not to be

### Requirement: End-to-end tests verify the application works, not that pages respond

The end-to-end suite SHALL drive a real browser through the application's real flows and SHALL assert on
observable outcomes: that a chart received data and rendered marks, that a form submission produced the
intended change, that an emailed link resolves to the intended page. A test that asserts only that a page
returned a success status SHALL NOT satisfy a flow requirement.

#### Scenario: The dashboard loads with charts

- **WHEN** an authenticated user opens the dashboard
- **THEN** the test asserts the chart's data request succeeded and that marks were rendered, rather than
      only that the page returned successfully

#### Scenario: A password reset completes

- **WHEN** a password is reset and the link from the captured email is followed
- **THEN** the test asserts the new password authenticates and the old one does not

#### Scenario: A range change updates the figures

- **WHEN** a date range is changed on a dashboard page
- **THEN** the test asserts the summary figures match those of a freshly loaded page for the new range

#### Scenario: A failure is diagnosable

- **WHEN** an end-to-end test fails
- **THEN** a screenshot and the captured logs are attached to the failure

### Requirement: Repository invariants are enforced by tests

The suite SHALL assert the repository-level properties that other changes in this plan establish: the
licence is declared identically everywhere and every source file carries the notice; no agent-tooling
symlink is broken and no artefact is physically duplicated; no deployment file carries a machine-specific
path or a retired hostname; README badges are either static or on a documented allowlist; every path named
in the documentation exists; markdown and shell scripts lint cleanly; and the cost figures affected by a
correctness fix are documented.

#### Scenario: A licence declaration drifts

- **WHEN** one artefact's licence statement differs from the others
- **THEN** a test fails naming the artefact and both values

#### Scenario: A symlink is broken

- **WHEN** an agent-tooling symlink's target does not exist
- **THEN** a test fails naming the link, by opening the target rather than listing the link

#### Scenario: A machine-specific path reappears

- **WHEN** a deployment file contains a host-specific path or the retired hostname
- **THEN** a test fails naming the file and line

#### Scenario: The forbidden-value list grows silently

- **WHEN** a value is added to the forbidden list
- **THEN** a review-visible diff results, because the list is a single committed file rather than a value
      repeated in each test

### Requirement: A new test requires no new tooling

A test SHALL be written with the tooling the repository already declares. A test requiring a new
dependency SHALL add it to the declared dependency set in the same change, and a test requiring a new
runtime service SHALL reuse an existing service.

#### Scenario: A test needs a fixture

- **WHEN** a new test needs a tenant, a user, a bill or a tariff
- **THEN** it uses a declared fixture rather than constructing rows inline

#### Scenario: A test needs the current time

- **WHEN** a test needs a date
- **THEN** it uses the controllable time source rather than reading the wall clock, verified by a check
      that fails on a direct wall-clock read inside a test
