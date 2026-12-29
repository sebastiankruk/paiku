# derived-data-correctness Specification

## Purpose

Defines that derived data — the aggregates, estimates and status indicators the application presents —
does not depend on evaluation order, on a predicate that matches nothing, or on a hardcoded identifier,
and that each correction is pinned by a test.

## Requirements

### Requirement: Order-dependent aggregates are deterministic and declared honestly

An aggregate whose result depends on the order in which rows are supplied SHALL either be made
order-independent, or be declared unsafe for the parallel execution plans that would reorder them. It
SHALL NOT be declared safe for parallel execution while depending on order. Where an aggregate reports
the first or last row of a group, the result SHALL be the first or last row by a stated ordering, not by
scan order.

#### Scenario: A parallel plan reorders rows

- **GIVEN** a group of rows where the first and last rows differ in the aggregated value
- **WHEN** the aggregate is computed with parallel execution enabled and with the rows supplied in a
  different physical order
- **THEN** the result is identical, because the aggregate is order-independent

#### Scenario: An aggregate reports the end of a bucket

- **GIVEN** a bucket of rows and a value that changes across them
- **WHEN** the end-of-bucket value is computed
- **THEN** it is the value from the row with the greatest ordering key in that bucket, independent of
  physical order

#### Scenario: A declaration does not match the implementation

- **GIVEN** an aggregate declared safe for parallel execution
- **WHEN** a check compares the declaration against whether the aggregate's result depends on row order
- **THEN** it fails, so an order-dependent aggregate cannot claim to be parallel-safe

### Requirement: Validity-window joins match the rows they mean to match

A join matching a validity-windowed row to a point in time SHALL match every row whose window contains
that point, and SHALL NOT require the window's bounds to straddle the point in a way that excludes
nearly every row. A join whose predicate is inverted SHALL be corrected, and the correction SHALL be
pinned by a test using a window that contains the point.

#### Scenario: A row whose window contains the point

- **GIVEN** a validity row that is open-ended and whose start is before the point being evaluated
- **WHEN** the join is evaluated at that point
- **THEN** the row matches

#### Scenario: A row whose window ends before the point

- **GIVEN** a validity row whose end is before the point being evaluated
- **WHEN** the join is evaluated at that point
- **THEN** the row does not match

#### Scenario: A row whose window starts after the point

- **GIVEN** a validity row whose start is after the point being evaluated
- **WHEN** the join is evaluated at that point
- **THEN** the row does not match

#### Scenario: A straddling row

- **GIVEN** a validity row whose start is before the point and whose end is after it
- **WHEN** the join is evaluated at that point
- **THEN** the row matches, which is the case the current inverted predicate matches and the case the
  general case does not

#### Scenario: The same predicate in more than one place

- **WHEN** the corrected predicate is applied
- **THEN** every location that used the inverted form is corrected, verified by a check that finds no
  remaining occurrence of the inverted form anywhere in the query and function files

### Requirement: A figure affected by a correctness fix is called out, not changed quietly

When a correction changes a value the application presents, the change SHALL be recorded in the
migration notes and in the change log, stating what was wrong, what it now produces, and which figures
are affected, so that a reader who remembers the previous figure recognises the new one as the fix
rather than as a regression.

#### Scenario: A corrected predicate changes an estimate

- **WHEN** the validity-predicate correction is applied
- **THEN** the migration notes and the change log record that the affected figure was understated, why,
  and in which direction it now moves

#### Scenario: A reader compares figures before and after

- **WHEN** a reader sees the affected figure has changed
- **THEN** the change log entry for that version explains the change

### Requirement: No database object hardcodes an identifier

A database function SHALL NOT contain a literal tenant, user or resource identifier. Every such
identifier SHALL be a parameter. A check SHALL fail if a literal identifier is found in a database
function's body.

#### Scenario: A function hardcodes a tenant

- **GIVEN** a database function containing a literal tenant identifier in its body
- **WHEN** the identifier check runs
- **THEN** it fails and names the function and the line

#### Scenario: The same function is called for several tenants

- **WHEN** the function is called for each of several tenants
- **THEN** each call produces that tenant's result, and none produces another tenant's

### Requirement: Dead database objects and queries are removed

A database function, view or query resource with no caller SHALL be removed, and the removal of a
function or view SHALL be accompanied by a migration so no installed instance retains it. A query
resource referring to a function that does not exist SHALL be removed rather than left in place, because
its failure mode is a runtime error rather than an import error.

#### Scenario: A caller-less function is removed

- **WHEN** the identifier check runs
- **THEN** it finds no function or view in the schema that no query, model or migration references

#### Scenario: A removed function is dropped on an existing installation

- **GIVEN** an installation that has a function this change removes
- **WHEN** the migrations are applied
- **THEN** the function is dropped, verified against an instance built from the previous migrations

#### Scenario: A query resource calls a function that does not exist

- **GIVEN** a query resource whose text calls a function absent from the database definitions
- **WHEN** a check resolves every function named by every query resource
- **THEN** it fails and names both the resource and the missing function

### Requirement: Status indicators reflect when they were computed

A status indicator whose computation has moved off the request path SHALL carry the age of the value it
is displaying. When no value has been computed, or the value is older than a declared maximum age, the
indicator SHALL state that its status is unknown rather than displaying a value that may no longer hold.

#### Scenario: A fresh status exists

- **WHEN** a status was computed within the declared maximum age
- **THEN** the indicator displays it

#### Scenario: The status is stale

- **WHEN** the most recent computed status is older than the declared maximum age
- **THEN** the indicator states that the status is unknown
- **AND** it does not display the stale value as though it were current

#### Scenario: No status has ever been computed

- **WHEN** a tenant has no computed status
- **THEN** the indicator states that the status is unknown, and the application has a way to compute it

#### Scenario: A user needs to know why the status is unknown

- **WHEN** the indicator shows an unknown status
- **THEN** it names the condition, distinguishing "never computed" from "computed too long ago"
