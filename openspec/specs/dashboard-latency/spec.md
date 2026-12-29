# dashboard-latency Specification

## Purpose

Defines a measurable budget for the dashboard and storage pages over long date ranges, and requires
that the budget be enforced rather than assumed.

## Requirements

### Requirement: Dashboard pages meet a stated latency and round-trip budget

`/dashboard` and `/dashboard/storage` SHALL each complete within a declared wall-clock budget and
within a declared number of database round-trips, when rendered for a tenant holding five years of
data in a database containing several tenants. Both budgets SHALL be enforced by a test that runs
against a real PostgreSQL instance seeded with that data, and that test SHALL fail when either budget
is exceeded.

#### Scenario: A five-year range is rendered

- **GIVEN** a database seeded with five years of data for a tenant, alongside several other tenants
- **WHEN** `/dashboard` is requested with a five-year range
- **THEN** the response completes within the declared wall-clock budget
- **AND** the request performs no more than the declared number of database round-trips

#### Scenario: The storage page is rendered

- **WHEN** `/dashboard/storage` is requested with a five-year range
- **THEN** it completes within the declared budget on both measures

#### Scenario: A regression is introduced

- **GIVEN** a change that reintroduces a full scan on the dashboard path
- **WHEN** the budget test runs
- **THEN** it fails and reports the measured time and round-trip count against the budget

#### Scenario: The budget test runs against a real database engine

- **WHEN** the budget test executes
- **THEN** it runs against PostgreSQL rather than an in-memory substitute, because the query shapes
  under test use window functions, recursive common table expressions and timestamp arithmetic that a
  substitute would not evaluate the same way

### Requirement: Cost scales with the requested range, not with total history

The cost of rendering a page for a range SHALL grow with the size of the range requested, not with the
total amount of history the tenant holds. A range covering a small fraction of the stored history SHALL
cost substantially less than a range covering all of it.

#### Scenario: A short range is cheap and a long range is not, but the long one is bounded

- **GIVEN** a tenant holding five years of data
- **WHEN** the same page is rendered for a one-week range and then for a five-year range
- **THEN** the one-week render completes within budget
- **AND** the five-year render also completes within budget, and the ratio between them is consistent
  with the ratio of the ranges rather than being flat

#### Scenario: Adding history does not change the cost of a fixed range

- **GIVEN** a tenant holding three years of data and a tenant holding five
- **WHEN** both render the same fixed one-year range
- **THEN** the two renders cost approximately the same, rather than the longer history costing
  proportionally more

### Requirement: Cost scales with the requested tenant, not with every tenant

The cost of a tenant-scoped query SHALL be governed by the amount of data belonging to that tenant,
not by the total across all tenants. A query filtering on a tenant SHALL not read rows belonging to
other tenants.

#### Scenario: A tenant's page is rendered in a multi-tenant database

- **GIVEN** a database with one tenant holding five years of data and several tenants holding less
- **WHEN** the largest tenant's dashboard is rendered
- **THEN** the query plan for the tenant-filtered access paths reads that tenant's rows only, verified
  by inspecting the plan rather than by timing

#### Scenario: A tenant with little data is rendered

- **WHEN** a newly created tenant's dashboard is rendered
- **THEN** it completes within budget without regard to how much data other tenants hold

### Requirement: Changing the date range does not repeat the page's server-side work

Selecting a different date range SHALL NOT cause the page's server-side computation to run again.
Changing the range SHALL request only the data whose values differ, and the page's summary figures
SHALL be refreshed from that request.

#### Scenario: The user selects a different range

- **GIVEN** a dashboard page is displayed
- **WHEN** the user selects a different range
- **THEN** the chart data and the page's summary figures update without the page being reloaded
- **AND** no server-side computation that belongs to the initial page render is repeated

#### Scenario: The summary figures update

- **WHEN** the range changes
- **THEN** the summary figures shown correspond to the new range, verified by comparing them against
  a freshly loaded page for that range

#### Scenario: The server-side work is not repeated

- **WHEN** the range changes several times in one session
- **THEN** each change performs no more database round-trips than the dedicated data endpoint needs,
  and none of the initial render's round-trips recur

### Requirement: The budget is stated in the repository and can be changed deliberately

The budgets SHALL be declared as values in the repository rather than embedded in a test, with a stated
rationale. Lowering a budget SHALL be a deliberate act that fails the test if the change does not also
bring the implementation within it.

#### Scenario: A budget is changed

- **GIVEN** a budget value is edited
- **WHEN** the budget test runs
- **THEN** it evaluates against the new value, so a budget that is loosened without improving the
  implementation still passes and is visible as such in the diff

#### Scenario: The budget is documented

- **WHEN** the declared budgets are read
- **THEN** each states what it protects and what the expected measurement conditions are, including the
  dataset size and the number of tenants
