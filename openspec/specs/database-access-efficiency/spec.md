# database-access-efficiency Specification

## Purpose

Defines how tenant-partitioned data is indexed, how range predicates are written so they can use those
indexes, how expensive computation is bounded to the work a request actually needs, and how per-row
database round-trips are eliminated.

## Requirements

### Requirement: Tenant-partitioned tables are indexed with the tenant as the leading column

Every table whose rows belong to a tenant SHALL have an index whose leading column is the tenant
identifier. Where the table is also queried by time, the timestamp SHALL be the second column. A check
SHALL fail if a tenant-partitioned table lacks such an index.

#### Scenario: A tenant-filtered range query

- **WHEN** a query filters on a tenant identifier and a timestamp range
- **THEN** the plan uses the tenant-leading index rather than reading the table, verified by inspecting
  the plan

#### Scenario: A tenant-partitioned table has no tenant-leading index

- **GIVEN** a model declares a tenant-partitioned table with no such index
- **WHEN** the index check runs
- **THEN** it fails and names the table

#### Scenario: A new tenant-partitioned table is added

- **GIVEN** a model declares a new tenant-partitioned table
- **WHEN** the index check runs without an index having been added
- **THEN** it fails, so the omission is caught at review rather than discovered in production

### Requirement: Range predicates can use an index

A predicate that filters a timestamp column by a range SHALL compare the column directly against a
bound rather than comparing a transformed form of the column. The application SHALL NOT emit a
predicate that requires the database to transform the indexed column to evaluate it.

#### Scenario: A bounded range is filtered

- **WHEN** a query filters a timestamp column between two bounds
- **THEN** the plan uses the index on that column, verified by inspecting the plan

#### Scenario: A predicate transforms the column

- **GIVEN** a query filters a range using a cast or a function applied to the timestamp column
- **WHEN** a check inspects the query's predicates for such a transformation on the filtered column
- **THEN** it fails and names the query

#### Scenario: An existing range includes its end date in full

- **WHEN** a range's end bound falls on a date with data later in that day
- **THEN** the result is unchanged from the previous semantics, which included the whole end date

### Requirement: Per-request computation parameters are computed once

A value that depends only on the request — such as the time bucket a row falls into — SHALL be computed
once per request and passed as a bound parameter. It SHALL NOT appear in a grouping key as an expression
that the database re-evaluates per row.

#### Scenario: A chart request is generated

- **WHEN** a chart query is built for a range
- **THEN** the bucket granularity is supplied as a parameter, and the grouping key contains only the
  bucketed column

#### Scenario: The granularity rule is changed

- **GIVEN** the rule choosing a bucket granularity from a range length is changed
- **WHEN** chart queries are generated for ranges on both sides of each threshold
- **THEN** the new rule applies, verified by a unit test of the rule itself with no database involved

#### Scenario: The same granularity is chosen for a request

- **WHEN** a chart query is executed
- **THEN** the granularity is evaluated once for the request, not once per row

### Requirement: Expensive computation is bounded to the work needed

A computation that derives rows from stored rows SHALL process only the rows after the last one already
stored, rather than recomputing from the beginning of history and discarding the result. Two
computations of the same thing — one incremental, one from scratch — SHALL produce equal results over a
seeded range for every tenant in the fixture.

#### Scenario: An incremental computation is compared against a full one

- **GIVEN** a seeded dataset with several tenants and an interrupted history
- **WHEN** the incremental derivation is compared against a full recomputation over the same range
- **THEN** every derived value is equal for every tenant

#### Scenario: The incremental boundary is off by one

- **GIVEN** the incremental computation's boundary is deliberately shifted by one row
- **WHEN** the comparison test runs
- **THEN** it fails and names the differing value, so the regression test is known to be capable of
  catching this class of defect

#### Scenario: A tenant has no stored rows yet

- **WHEN** the incremental derivation runs for a tenant with no previously stored derived rows
- **THEN** it processes that tenant's full history and produces the same result as a full
  recomputation

#### Scenario: Two tenants are derived in one pass

- **GIVEN** several tenants each hold data
- **WHEN** the derivation runs for each
- **THEN** no tenant's rows are read or written as part of another tenant's derivation

### Requirement: Multi-row operations use one statement

An operation that processes a set of rows of the same kind SHALL be issued as one statement rather than
as one round-trip per row. The number of round-trips an operation performs SHALL not grow with the
number of rows it processes.

#### Scenario: Thirty days of daily aggregates

- **WHEN** daily aggregates are computed for a thirty-day range
- **THEN** the operation issues one database round-trip rather than one per day
- **AND** the computed values are equal to what the per-day form produced

#### Scenario: A per-row loop is introduced

- **GIVEN** an operation containing a loop that issues a query on each iteration
- **WHEN** a check inspects the operations that process per-row data
- **THEN** it fails and names the operation, so the pattern cannot be reintroduced silently

#### Scenario: A daily aggregate's date predicate

- **WHEN** a daily aggregate is computed for one day
- **THEN** the predicate is a bounded range comparison on the timestamp column, and the plan uses the
  index

### Requirement: Per-render work is computed once per request

A value that is needed by every rendered page and that does not vary within a request SHALL be computed
at most once per request. The shared rendering helper SHALL NOT perform a database query.

#### Scenario: Any page is rendered

- **WHEN** any page is rendered
- **THEN** no database query is issued by the rendering helper

#### Scenario: Several pages are rendered in one request

- **WHEN** a request renders more than one template that needs the same per-request value
- **THEN** the value is obtained once and reused

#### Scenario: The login page is rendered

- **WHEN** an unauthenticated visitor loads the login page
- **THEN** rendering it does not create or modify any row, and its round-trip count does not grow with
  the number of times the page is loaded
