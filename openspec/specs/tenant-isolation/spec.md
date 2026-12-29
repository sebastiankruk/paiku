# tenant-isolation Specification

## Purpose

Defines the guarantee that no signed-in user's request may reach another tenant's data, in any
operation, by supplying an object identifier.

## Requirements

### Requirement: Tenant-scoped reads are limited to the calling tenant

Every operation that returns a single tenant-owned object SHALL return it only when it belongs to the
authenticated tenant. An object belonging to another tenant SHALL be indistinguishable from an
object that does not exist, so that a caller cannot use the endpoint to learn which identifiers are
real.

#### Scenario: Reading another tenant's bill

- **GIVEN** tenant A and tenant B each have a bill, and a user signed in to tenant A
- **WHEN** that user requests tenant B's bill by its identifier
- **THEN** the response is the not-found response
- **AND** the response body contains no field from tenant B's bill

#### Scenario: Reading another tenant's tariff

- **GIVEN** tenant A and tenant B each have a tariff
- **WHEN** a user signed in to tenant A requests tenant B's tariff by its identifier
- **THEN** the response is the not-found response

#### Scenario: Listing bills and tariffs

- **WHEN** a user lists their bills or tariffs
- **THEN** every returned row belongs to the authenticated tenant

#### Scenario: A caller probes identifiers to enumerate existence

- **GIVEN** identifiers 1 through 20, of which 7 belong to another tenant
- **WHEN** an authenticated user requests each and records the status code
- **THEN** the status code and body for the 7 other-tenant identifiers are identical to those for
  identifiers that do not exist

### Requirement: Tenant-scoped writes cannot reach another tenant's rows

Creating, modifying and deleting a tenant-owned object SHALL be restricted to the authenticated
tenant's own rows. An update SHALL NOT change an object's owning tenant, so a write against another
tenant's identifier cannot transfer the object into the caller's tenant, and cannot remove it from the
original tenant's view.

#### Scenario: Updating another tenant's bill

- **GIVEN** tenant B has a bill
- **WHEN** a user signed in to tenant A posts an update to that bill's identifier
- **THEN** no row is modified
- **AND** tenant B's bill still belongs to tenant B
- **AND** tenant B still sees that bill in their list

#### Scenario: Deleting another tenant's bill

- **GIVEN** tenant B has a bill
- **WHEN** a user signed in to tenant A posts a delete to that bill's identifier
- **THEN** no row is deleted and tenant B's bill still exists

#### Scenario: Same, for tariffs

- **GIVEN** tenant B has a tariff
- **WHEN** a user signed in to tenant A updates or deletes that tariff's identifier
- **THEN** no row is changed or deleted and tenant B's tariff is unaffected

#### Scenario: Legitimate write still works

- **WHEN** a user creates, updates and deletes their own bill and tariff
- **THEN** each operation succeeds and affects only their own rows

### Requirement: A tenant cannot act on another tenant's scheduled work

An endpoint that schedules synchronisation for a tenant SHALL verify that the requested tenant is
the authenticated user's tenant, or that the caller is an administrator. It SHALL reject a request
naming another tenant.

#### Scenario: A user triggers a sync for their own tenant

- **WHEN** a user requests a synchronisation naming their own tenant
- **THEN** the request is accepted and work is scheduled for that tenant

#### Scenario: A user triggers a sync for another tenant

- **GIVEN** tenant B exists
- **WHEN** a user signed in to tenant A requests a synchronisation naming tenant B
- **THEN** the request is refused
- **AND** no work is scheduled for tenant B

#### Scenario: An administrator triggers a sync

- **WHEN** an administrator requests a synchronisation naming any tenant
- **THEN** the request is accepted for that tenant

### Requirement: Long-running tenant operations do not occupy a request worker

An administrative action that performs a full or partial re-ingest SHALL schedule the work and return
promptly, rather than performing it inside the request. The handler SHALL NOT run for longer than a
configured request budget.

#### Scenario: An administrator requests a full resync

- **WHEN** an administrator requests a full resync for a tenant with three years of history
- **THEN** the request returns within the configured budget without waiting for the ingest
- **AND** work is recorded for the scheduler to perform

#### Scenario: A request exceeds the budget

- **GIVEN** a handler that would exceed the request budget
- **WHEN** a test measures the handler's response time against a tenant holding several years of data
- **THEN** the measured time is within the budget and did not grow with the amount of history
