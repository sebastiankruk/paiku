# tariff-management Specification

## Purpose

Defines how tariff periods are stored, where their rates come from, how confidently they are known, and
how a figure computed today can be recomputed against the rates that applied to the period it covers.

## Requirements

### Requirement: A tariff period records its regime, components, limits and feed-in value

Each tariff period SHALL record the settlement regime it belongs to; its per-kilowatthour components;
its per-period charges; its tax rate; its validity window; the annual grid-withdrawal limit in force
during it, if any, with the rate applying above that limit; and the value of deposited energy. A period
declaring a limit SHALL be able to express both the in-period and the over-limit rates for both the
energy and the distribution components, because the Polish measures that introduced limits changed
distribution rates as well as energy rates.

#### Scenario: A period with no limit

- **WHEN** a tariff period declares no annual limit
- **THEN** its limit and over-limit values are absent rather than zero, so the absence is distinguishable
  from a limit of zero

#### Scenario: A period with a limit

- **WHEN** a tariff period declares an annual limit
- **THEN** it carries both the in-period rate and the rate applying above the limit

#### Scenario: A regime is recorded

- **WHEN** a tariff period is read
- **THEN** its settlement regime is known, and the figure computed with it records that regime

### Requirement: Every rate carries its provenance and a confidence

Each tariff period SHALL record where its rates came from, and whether they are **assumed** or
**confirmed**. A rate with no recorded source SHALL not be presented as reliable. The confidence marker
SHALL be visible wherever a figure produced with that period is displayed.

#### Scenario: An assumed rate produces a figure

- **WHEN** a savings figure uses a tariff period marked as assumed
- **THEN** the figure is displayed with that marker, so a reader knows it rests on an unverified rate

#### Scenario: A rate is confirmed

- **WHEN** a period's rate has been verified against its stated source
- **THEN** its confidence changes to confirmed and the source is recorded

#### Scenario: A period has no source

- **GIVEN** a tariff period with no recorded source
- **WHEN** it is loaded
- **THEN** it is treated as assumed, and a figure using it says so

### Requirement: Rates ship as a reviewable versioned dataset and are loadable without data loss

The repository SHALL contain a tariff dataset as a structured, reviewable file, each entry carrying its
period, its rates and its provenance. A load command SHALL apply it. Loading SHALL NOT overwrite a
period the user has edited or confirmed.

#### Scenario: A fresh installation is loaded

- **WHEN** the load command runs on an installation with no tariff periods
- **THEN** every period in the dataset is present

#### Scenario: A confirmed period is reloaded

- **GIVEN** the user has edited or confirmed a period
- **WHEN** the load command runs again
- **THEN** that period is unchanged and the command reports how many periods it skipped and why

#### Scenario: The dataset is reviewed in a diff

- **WHEN** a proposed change to the dataset is reviewed
- **THEN** the review shows the period, the rate that changed, the previous value and the provenance of
  the new value

#### Scenario: The dataset is malformed

- **WHEN** the dataset contains an entry with a missing component, an inverted validity window, or a
  limit whose over-limit rate is absent
- **THEN** loading fails and names the entry and the problem, rather than loading a partial dataset

### Requirement: Rates are fetched automatically from no external source

The application SHALL NOT retrieve tariff rates from a remote service or by reading a third-party web
page. Rates enter the system only through the shipped dataset or through the user's own entry.

#### Scenario: No network retrieval exists

- **WHEN** the application is inspected for a rate retrieval path
- **THEN** none exists

#### Scenario: A user adds a new period

- **WHEN** a user enters a rate for a period not in the dataset
- **THEN** it is accepted, and it is marked as user-entered rather than as shipped, so the two are
  distinguishable

### Requirement: Figures are recomputable against the rates of their period

A figure SHALL be computed against the tariff period applicable to the period it covers, not against the
current rates. The tariff version a figure was computed with SHALL be recorded so the figure can be
recomputed after a rate correction and the difference explained.

#### Scenario: A figure is recomputed after a correction

- **WHEN** a tariff period is corrected and affected figures are recomputed
- **THEN** the figure is recomputed against the corrected period
- **AND** the previous figure and the reason for the difference are available

#### Scenario: A user asks how a figure was produced

- **WHEN** a reader inspects a figure
- **THEN** they can see which tariff period and version produced it, and with what confidence

#### Scenario: A period is missing for part of a range

- **WHEN** the requested range contains days with no tariff period
- **THEN** the figure for those days is reported as unavailable, and the figure is not silently computed
  at a neighbouring period's rate
