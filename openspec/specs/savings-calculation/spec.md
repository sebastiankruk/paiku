# savings-calculation Specification

## Purpose

Defines how the application computes what a photovoltaic installation has saved — per bill period and
cumulatively — by comparing the scenario with the installation against the scenario without it, using
the tariff applicable to each period, and by distinguishing measured figures from modelled ones.

## Requirements

### Requirement: Savings are computed as a difference between two scenarios

The application SHALL compute savings as the difference between a scenario with the installation and a
scenario without it. The scenario with the installation SHALL be charged only for energy withdrawn from
the grid. The scenario without the installation SHALL be charged for the installation's own consumption
as well, on the assumption that a household without the installation would have purchased all of it.
Both scenarios SHALL be evaluated with the tariff period applicable to each day or period being priced,
and SHALL include the tax rate in force for that period.

#### Scenario: A day entirely covered by the installation

- **WHEN** a day has no energy withdrawn from the grid
- **THEN** the scenario with the installation is charged nothing for energy on that day
- **AND** the scenario without the installation is charged for the whole day's consumption
- **AND** the difference is the whole day's consumption valued at that day's tariff

#### Scenario: A day with grid purchases

- **WHEN** a day has some energy withdrawn from the grid and the rest covered by the installation
- **THEN** the scenario with the installation is charged only for the withdrawn portion
- **AND** the difference is the covered portion valued at that day's tariff

#### Scenario: The tax rate changed within the period

- **WHEN** the tax rate differs between two tariff periods
- **THEN** each period is valued at its own tax rate
- **AND** the two are summed, rather than a single rate being applied across the whole span

#### Scenario: Amounts are exact

- **WHEN** any amount is computed, stored or displayed
- **THEN** it is computed and stored as an exact decimal, never as a floating-point value

### Requirement: Fixed per-period charges are identified as common to both scenarios

Charges that apply per billing period regardless of consumption — subscription, fixed network fee,
transitional fee and capacity fee — SHALL be reported as paid in both scenarios and SHALL NOT contribute
to the savings figure. The application SHALL state this exclusion where the figure is shown. Where a
capacity charge is bracket-based on annual consumption, the reduction an installation may achieve by
moving into a lower bracket SHALL be modelled as a separate, separately labelled line rather than folded
into the energy saving.

#### Scenario: Both scenarios carry the same subscription charge

- **WHEN** a bill period is evaluated
- **THEN** the subscription charge appears once in the per-period breakdown, marked as common to both
  scenarios
- **AND** it is absent from the savings figure

#### Scenario: The scenarios land in different capacity brackets

- **WHEN** the consumption in the scenario without the installation falls into a higher capacity bracket
  than the scenario with it
- **THEN** the difference in capacity charge is reported as its own labelled line
- **AND** it is not included in the energy saving line

#### Scenario: A reader wants to know what is excluded

- **WHEN** a reader views a savings figure
- **THEN** the charges excluded from it are listed with the reason for their exclusion

### Requirement: A bill period spanning a tariff change is split and prorated

A bill period SHALL be divided at any tariff boundary it spans. Each fragment SHALL be valued with the
tariff in force for that fragment. Charges that exist per billing period SHALL be apportioned to
fragments by the fragment's share of the period's days. The fragments SHALL sum to the whole period's
figure.

#### Scenario: A rate changes mid-period

- **WHEN** a bill period spans two tariff periods
- **THEN** it is divided at the boundary
- **AND** each fragment is valued at its own period's rates
- **AND** the sum equals what the undivided period would produce if a single rate had applied

#### Scenario: The split basis is consumption rather than days

- **GIVEN** a period split where one fragment consumed most of the energy and few of the days
- **WHEN** the per-period charges are apportioned
- **THEN** they are apportioned by days, not by consumption, and the basis is stated

#### Scenario: A period lies entirely within one tariff period

- **WHEN** a bill period falls inside a single tariff period
- **THEN** it is not split and is valued directly

### Requirement: Net-metering is modelled explicitly

The model SHALL apply the settlement regime's deposit return coefficient, SHALL read that coefficient
from configuration rather than embedding it in a calculation, and SHALL record the value used with
every figure it produces. The coefficient SHALL NOT be the same quantity as any per-installation
behavioural estimate of how much output is deposited.

#### Scenario: The deposit coefficient is configurable

- **WHEN** the settlement coefficient is changed in configuration
- **THEN** the savings calculation uses the new value and records it with the figure

#### Scenario: A coefficient appears as a literal in a calculation

- **GIVEN** a calculation containing a hardcoded deposit coefficient
- **WHEN** a check inspects the calculation and function definitions
- **THEN** it fails and names the location

#### Scenario: The regime is recorded on the figure

- **WHEN** a savings figure is displayed
- **THEN** it records the settlement regime and the coefficient used to produce it

### Requirement: Expired deposit value is reported separately

Energy deposited under the settlement regime that expired without being withdrawn SHALL be valued, and
that value SHALL be reported as its own line alongside the savings figure. It SHALL NOT be subtracted
from the savings figure.

#### Scenario: Deposited energy expired unused

- **WHEN** the deposit account contains energy deposited more than the regime's expiry period ago and
  never withdrawn
- **THEN** its value is reported on its own line
- **AND** the savings figure is not reduced by it

#### Scenario: A reader sees both figures

- **WHEN** a reader views the cumulative result
- **THEN** the savings and the forfeited deposit value are both visible, and it is stated that the
  savings are smaller for a reason related to the second figure

#### Scenario: The deposit age is unavailable

- **WHEN** the age of deposited energy cannot be determined
- **THEN** the forfeited-value line states that it is unavailable and why, rather than showing zero

### Requirement: Annual withdrawal limits are applied cumulatively, per scenario

Where a tariff period declares an annual limit on energy withdrawn from the grid, the application SHALL
track cumulative withdrawal per calendar year **separately for each scenario**, SHALL apply the
in-period rate up to the limit and the over-limit rate above it, and SHALL NOT apply a limit decision
computed independently of the accumulation.

#### Scenario: The two scenarios cross the limit at different times

- **WHEN** a tariff period has an annual withdrawal limit
- **THEN** the scenario without the installation reaches it earlier than the scenario with it
- **AND** each scenario is charged at the in-period rate for its own cumulative total up to the limit

#### Scenario: A day crosses the limit mid-way

- **WHEN** cumulative withdrawal crosses the limit partway through a day
- **THEN** the portion up to the limit is charged at the in-period rate and the portion above at the
  over-limit rate

#### Scenario: The year resets

- **WHEN** the calendar year changes
- **THEN** both scenarios' accumulations reset, and the reset is not applied per day in isolation

#### Scenario: The limit is not declared

- **WHEN** a tariff period declares no limit
- **THEN** no limit logic applies to it, and no limit is inferred

### Requirement: Measured and modelled figures are distinguished and never merged

The application SHALL compute a measured figure for bill periods where a bill has been entered, and a
modelled figure for days not covered by a bill. The two SHALL be presented separately, each labelled by
how it was derived, and the days covered by each SHALL be stated. A modelled figure SHALL NOT be
presented as a measured one, and no total SHALL be published without its split.

#### Scenario: A tenant has bills for part of the period

- **WHEN** a savings report is produced for a period covering both billed and unbilled days
- **THEN** it shows the measured total for the billed days and the modelled total for the unbilled days
- **AND** it states the number of days in each

#### Scenario: No bills have been entered

- **WHEN** a tenant has entered no bills
- **THEN** every figure is labelled modelled, and the page states that no figure has been checked
  against an invoice

#### Scenario: A total is displayed

- **WHEN** any combined total is displayed
- **THEN** the split between measured and modelled is visible on the same screen

### Requirement: The modelled and measured figures are cross-checkable

The application SHALL be able to compute both the measured and the modelled figure for the days a bill
covers, and their divergence SHALL be computable. A divergence beyond a stated tolerance SHALL be
reported rather than hidden, because it means one of the two calculations is wrong.

#### Scenario: The two agree

- **WHEN** both are computed for a billed period
- **THEN** their divergence is within the stated tolerance

#### Scenario: The two disagree materially

- **WHEN** the divergence exceeds the stated tolerance
- **THEN** it is reported, identifying the period and the magnitude, so the discrepancy is investigated
  rather than averaged away

#### Scenario: A tariff correction changes history

- **WHEN** a tariff period is corrected
- **THEN** the affected figures are recomputed and the correction is recorded, rather than the previously
  displayed figure being silently replaced
