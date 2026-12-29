# savings-reporting Specification

## Purpose

Defines how the savings figures are presented: the cumulative result as the headline, per-period detail
below it, a chart over time, an explicit statement of method and confidence, and an export.

## Requirements

### Requirement: The cumulative result is the headline

The savings page SHALL lead with a cumulative figure covering the whole period for which data exists.
Below it SHALL appear the forfeited deposit value, the split between measured and modelled days, and the
capacity-bracket effect if any. The figure SHALL state the range it covers and the date it was computed.

#### Scenario: The page is opened

- **WHEN** a user opens the savings page
- **THEN** the cumulative figure is the first thing shown
- **AND** the range it covers, and when it was computed, are shown with it

#### Scenario: No data exists

- **WHEN** a tenant has no energy data
- **THEN** the page states that there is nothing to report rather than showing zero, because zero
  savings and no data look identical and mean different things

#### Scenario: Part of the range has no tariff data

- **WHEN** some days in the range have no applicable tariff period
- **THEN** the page states how many days are excluded and why

### Requirement: Per-period detail is available and reconciles with the headline

The page SHALL provide per-bill-period figures whose sum reconciles with the cumulative headline within
the stated tolerance. A user who disagrees with the headline SHALL be able to find the period they
disagree with.

#### Scenario: The periods are summed

- **WHEN** the per-period figures are summed
- **THEN** the sum equals the cumulative headline within the stated tolerance, or the difference is
  shown

#### Scenario: A user checks one period

- **WHEN** a user opens one bill period's detail
- **THEN** it shows the energy quantities, the tariff period and its confidence, the charges by
  category, the scenario totals and the resulting saving

### Requirement: Savings are charted over time

A cumulative savings curve and a per-period breakdown SHALL be available as a chart, following the
existing chart-endpoint pattern so that range selection behaves consistently with the other pages. The
chart SHALL use the same figures as the headline, not a separate calculation.

#### Scenario: A range is selected

- **WHEN** a user selects a range on the savings page
- **THEN** the chart and the headline update for that range

#### Scenario: The chart and the page disagree

- **GIVEN** the chart endpoint computes its own series
- **WHEN** a check compares the chart's endpoint total against the page's headline for the same range
- **THEN** it fails, so there is one calculation and not two

#### Scenario: A long range is requested

- **WHEN** a multi-year range is charted
- **THEN** the response completes within the declared dashboard budget, since this page reuses the same
  data path as the other dashboards

### Requirement: Method and assumptions are stated on the page

The page SHALL state the settlement regime, the deposit coefficient, the interpretation applied to
withdrawal limits, the exclusion of fixed per-period charges, and the boundary between measured and
modelled figures. Each assumption SHALL link to its explanation, and the page SHALL state plainly that
the figures are an estimate.

#### Scenario: A reader wants to know how the number was reached

- **WHEN** a reader opens the assumptions section
- **THEN** each assumption is stated with its reasoning and is reachable from the figure it affects

#### Scenario: An assumption is wrong

- **WHEN** a reader finds an assumption that does not hold for their installation
- **THEN** they can see which figures it affects, so they know which numbers to distrust

### Requirement: Money is formatted as an amount

All monetary values SHALL be formatted as locale-aware currency amounts with thousands separators and
either zero or two decimal places. Energy values SHALL continue to use the existing energy formatter, and
the two SHALL not be used interchangeably.

#### Scenario: A large amount is displayed

- **WHEN** a cumulative figure of tens of thousands of units is displayed
- **THEN** it is formatted with thousands separators and two decimal places, and is not rendered in
  scientific notation

#### Scenario: A value is negative

- **WHEN** a per-period figure is negative
- **THEN** it is displayed as a negative amount with the sign visible, rather than as an absolute value

#### Scenario: A formatter is used for the wrong quantity

- **GIVEN** a monetary value passed to the energy formatter, or an energy value passed to the currency
  formatter
- **WHEN** a check inspects the templates
- **THEN** it fails and names the mismatch, so a kilowatt-hour is never displayed as a currency amount

### Requirement: Figures can be exported

The user SHALL be able to export the per-period figures as a machine-readable file, containing the
quantities, the tariff period and its confidence, the category totals, and the assumptions in force, so
that a figure can be checked independently of the application.

#### Scenario: An export is requested

- **WHEN** a user exports the per-period figures
- **THEN** the file contains one record per period with its quantities, tariff period, confidence,
  category totals and the assumptions applied

#### Scenario: An export is re-read

- **WHEN** the exported file is summed externally
- **THEN** the external total reconciles with the page's cumulative figure within the stated tolerance
