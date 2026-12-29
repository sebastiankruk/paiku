# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

## 1. Tariff data model

- [x] 1.1 Add a migration extending `costs.energa_tariff` with `settlement_regime`, `feed_in_value`,
      `freeze_limit_kwh`, `over_limit_energy_price`, `over_limit_distribution_price`, `source`,
      `source_url` and `confidence`, all nullable so existing rows stay valid, and verify the migration
      applies and rolls back cleanly
- [x] 1.2 Add a migration extending `costs.energa_bills` with exact-decimal monetary columns for the
      amount actually paid, net and gross, nullable, and verify existing rows are unaffected
- [x] 1.3 Verify a tariff period with no limit stores null rather than zero, so absence is
      distinguishable from a zero limit
- [x] 1.4 Update `app/models/costs.py` for the new columns and verify a period round-trips through the
      model with its confidence and source intact
- [x] 1.5 Add a check failing on a hardcoded deposit coefficient in any calculation or database function,
      and verify it fails on `f_energy.ddl.sql:24`

## 2. Tariff seed dataset

- [x] 2.1 Write `costs/tariffs_seed.json` covering the periods the project can vouch for across the
      project's history, each with its components, its tax rate, its regime, its limit where one
      applied, and its source, marking each period `assumed` or `confirmed`
- [x] 2.2 Record in each entry the reasoning for the tax component in particular, since it changed more
      than once over the covered years, and verify no entry asserts a rate without a source
- [x] 2.3 Write a load command that applies the dataset, and verify a fresh installation ends with every
      period present
- [x] 2.4 Make the load command skip any period the user has edited or confirmed, report how many it
      skipped and why, and verify a second load changes nothing
- [x] 2.5 Make the load command fail on an entry with a missing component, an inverted validity window,
      or a limit whose over-limit rate is absent, naming the entry and the problem, and verify each
      failure
- [x] 2.6 Mark a user-entered period as user-entered rather than as shipped, and verify the two are
      distinguishable in the interface
- [x] 2.7 Verify no network retrieval path for rates exists anywhere in the application, by search

## 3. Bringing the gain function into use

- [x] 3.1 Rewrite the tariff join in `setup/db/functions/pv/f_energy_bills_compared.ddl.sql:31-34` to
      match a tariff overlapping the fragment rather than spanning the whole period, and verify a bill
      spanning a rate change now produces a value
- [x] 3.2 Replace the `INNER JOIN tenant.power` with a left join so a tenant with no power row still gets
      a figure, and verify it
- [x] 3.3 Split a bill period at each tariff boundary, value each fragment at its own rates, apportion
      per-period charges by the fragment's share of days, and verify the fragments sum to the undivided
      period's figure when a single rate applied
- [x] 3.4 Add a test that a per-period charge is apportioned by days rather than by consumption, using a
      fragment with most of the energy and few of the days
- [x] 3.5 Replace the `period_consumed` computation at lines 56-63, which re-invokes `pv.f_energy` once
      per bill row, with a bounded aggregate over the already-derived series, and verify the values are
      equal and the function's cost no longer scales with the number of bills
- [x] 3.6 Verify the audited figure for one bill against a hand calculation using the user's own invoice,
      and record the comparison

## 4. The calculation

- [x] 4.1 Compute the scenario-with-installation cost as grid withdrawal valued at the tariff in force,
      including the tax rate, and verify a day with no withdrawal costs nothing
- [x] 4.2 Compute the scenario-without-installation cost as total consumption valued at the same rates,
      and verify the difference on a fully covered day equals the day's consumption at that day's rate
- [x] 4.3 Write the daily reconstruction as one set-based statement using a date series joined to the
      tariff period in force for each date, and verify no per-row loop or dataframe library is involved
- [x] 4.4 Track cumulative annual grid withdrawal separately per scenario, apply the in-period rate up to
      the limit and the over-limit rate above it, and verify a day crossing the limit mid-way is split at
      the crossing point
- [x] 4.5 Verify the two scenarios cross an annual limit at different points and that each is charged
      according to its own accumulation, and verify the accumulation resets at the calendar year boundary
- [x] 4.6 Read the deposit coefficient from configuration with a documented default of 0.8, record it
      with every figure, and verify changing it changes the figures and the recorded value
- [x] 4.7 Compute the forfeited deposit value from the deposit age, report it on its own line without
      subtracting it from the saving, and verify the saving is unchanged by it
- [x] 4.8 Report the forfeited line as unavailable with its reason when the deposit age is unavailable,
      rather than as zero, and verify
- [x] 4.9 Compute the capacity-bracket effect as a separate labelled line using the bracket table, and
      verify it is absent from the energy saving line
- [x] 4.10 Store all amounts as exact decimals, and verify a recomputation over thousands of hourly rows
      matches a closed-form calculation to the cent

## 5. Cross-check

- [x] 5.1 Compute the measured and modelled figures for every billed period and report the divergence,
      and verify each tenant's divergence falls within the declared tolerance
- [x] 5.2 Deliberately introduce a discrepancy and verify the divergence check reports it with the period
      and the magnitude, so the check is known to be capable of failing
- [x] 5.3 Record the tariff version with every figure and recompute affected figures when a rate is
      corrected, preserving the previous figure and the reason for the difference, and verify
- [x] 5.4 Report days with no applicable tariff period as unavailable rather than pricing them at a
      neighbouring period's rate, and verify

## 6. The page

- [x] 6.1 Implement `/dashboard/gain`, replacing the `abort(404)` at `app/dashboard.py:301-305`, and
      verify the cumulative figure is the first thing rendered with its range and computation date
- [x] 6.2 Point the sidenav entry at the real page and verify no navigation entry 404s
- [x] 6.3 Add the forfeited deposit line, the measured/modelled day split and the capacity-bracket line
      below the headline, and verify each appears only when it has a value
- [x] 6.4 State "no data" distinctly from "zero savings" when no energy data exists, and verify both
      states are distinguishable
- [x] 6.5 Add the assumptions section covering regime, deposit coefficient, the withdrawal-limit
      interpretation, the fixed-charge exclusion and the measured/modelled boundary, each linking to its
      explanation in `docs/SAVINGS.md`, and verify each link resolves
- [x] 6.6 Add per-period detail showing quantities, tariff period with confidence, charges by category,
      both scenario totals and the saving, and verify the per-period figures sum to the headline within
      tolerance or the difference is shown
- [x] 6.7 Add the cumulative savings chart endpoint following the existing chart pattern, and verify the
      endpoint total equals the page's headline for the same range
- [x] 6.8 Verify the savings page honours the declared dashboard budget over a multi-year range
- [x] 6.9 Add a currency formatter alongside `print_kWh` using the configured locale, and verify a
      large amount renders with separators and two decimals, not in scientific notation
- [x] 6.10 Verify a negative per-period figure displays its sign, and add a check failing on a monetary
      value passed to the energy formatter or an energy value passed to the currency formatter
- [x] 6.11 Add the export endpoint producing a machine-readable file with one record per period including
      quantities, tariff period, confidence, category totals and assumptions, and verify an external sum
      of the export reconciles with the headline
- [x] 6.12 Put the feature behind a flag and enable it only after task 5.1 holds for every tenant, and
      verify disabling the flag reverts the page without affecting any stored quantity

## 7. Forms

- [x] 7.1 Add the monetary fields to the bill form, and verify a user can record what was actually paid
      and that the estimate can be compared against it
- [x] 7.2 Add the new tariff fields to the tariff form including regime, limits, feed-in value, source
      and confidence, and verify a user can add a period absent from the dataset
- [x] 7.3 Show money in `costs/bills.html` and `costs/tariffs.html`, which currently display no monetary
      values at all, and verify both render amounts
- [x] 7.4 Show the confidence marker on every tariff period in the interface, and verify an assumed period
      is visibly marked

## 8. Documentation and verification

- [x] 8.1 Write `docs/SAVINGS.md` explaining the two scenarios, the net-metering model, the deposit
      coefficient, the twelve-month expiry, the withdrawal-limit interpretation and its reasoning, the
      fixed-charge exclusion, the capacity-bracket effect, and the measured/modelled boundary, with each
      assumption stated as an assumption
- [x] 8.2 State in `docs/SAVINGS.md` that the figures are an estimate and that the invoice is the
      authority
- [x] 8.3 Note in `docs/SAVINGS.md` that net-billing settlement is not modelled, and that the regime is a
      stored field so it can be added
- [x] 8.4 Note the interaction with `dashboard-performance`'s validity-predicate fix, which changes
      `sent_to_vstorage` and `active_energy_excise` and therefore feeds this calculation
- [x] 8.5 Verify the whole change: the audited figure matches a hand calculation, the divergence check
      holds for every tenant, the page renders its headline and all labelled lines, the chart agrees with
      the headline, and the export reconciles