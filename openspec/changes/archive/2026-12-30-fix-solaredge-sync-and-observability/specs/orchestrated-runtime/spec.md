# orchestrated-runtime Delta Specification

## ADDED Requirements

### Requirement: Scheduled sync retries enforce cooldown and a daily failure cap

Automatic sync scheduling (`schedule_new_syncs.sql`) SHALL NOT immediately re-queue a tenant whose
previous sync failed. After a failed sync (`errors IS NOT NULL`), automatic scheduling SHALL wait
at least a bounded cooldown interval (minimum 60 minutes since `finished_at`) and SHALL NOT
schedule more than a bounded number of failed automatic attempts per tenant per day (maximum 4).
Manual per-tenant sync triggers (`schedule_new_sync_for_tenant.sql`) SHALL remain able to queue a
retry immediately.

#### Scenario: Failed sync is cooled down before automatic retry

- **WHEN** a tenant's automatic sync finishes with `errors IS NOT NULL` less than 60 minutes ago
- **THEN** `schedule_new_syncs.sql` does NOT insert a new `task.sync` row for that tenant

#### Scenario: Failed sync retries after cooldown elapses

- **WHEN** a tenant has fewer than 4 failed syncs today and the most recent failure finished more
  than 60 minutes ago
- **THEN** `schedule_new_syncs.sql` schedules a retry row for that tenant

#### Scenario: Daily automatic failure cap stops runaway retries

- **WHEN** a tenant already has 4 failed syncs today (`finished_at::date = CURRENT_TIMESTAMP::date`
  and `errors IS NOT NULL`)
- **THEN** `schedule_new_syncs.sql` does NOT schedule additional automatic retries until the next
  day

#### Scenario: Manual sync bypasses automatic failure backoff

- **WHEN** an operator or user triggers `schedule_new_sync_for_tenant.sql` for a tenant that failed
  earlier today and has no currently running sync (`finished_at IS NULL`)
- **THEN** a new `task.sync` row is scheduled immediately

### Requirement: Worker healthcheck uses only binaries present in the runtime image

The `worker` service healthcheck in `docker-compose.yml` and `docker-compose.prebuilt.yml` SHALL
verify that the `app.worker` process is alive using only tools installed in the runtime image
(Python stdlib `/proc` inspection) and SHALL NOT depend on `pgrep` or `procps`.

#### Scenario: Worker container reports healthy in python:3.12-slim

- **WHEN** the `worker` container is running `python -m app.worker` inside `python:3.12-slim`
- **THEN** the declared Docker healthcheck exits `0` without invoking `pgrep`

#### Scenario: Worker healthcheck fails when worker process is absent

- **WHEN** no `app.worker` process is present in `/proc`
- **THEN** the declared Docker healthcheck exits non-zero
