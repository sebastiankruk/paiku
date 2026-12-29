# Cost and Savings Methodology (`docs/SAVINGS.md`)

> **Important:** All figures produced by paiku are estimates derived from metered energy flows and
> stored tariff periods. **Your electricity provider's invoice is always the authority.** This
> document is not tax advice.

## Two Scenarios

Paiku compares two counterfactual scenarios over the same metered consumption history:

- **Scenario A (Without PV installation):** The entire household load (`pv.energy.consumed`) is
  purchased from the grid at the tariff period in force on each day.
- **Scenario B (With PV installation):** Only net grid withdrawal (`pv.energy.consumed_from_energa`)
  after direct self-consumption and virtual-storage withdrawals is purchased from the grid.

The energy saving for each period is `Scenario A - Scenario B`, computed in PostgreSQL with exact
`NUMERIC` arithmetic and rounded to two decimal places only for display and totals.

## Settlement Regime

Paiku models **net-metering only** (the Polish *opust* system in place for installations commissioned
before 1 April 2022, tracked across both pre- and post-April-2022 FIFO rules in
`pv.f_energa_storage`).

**Net-billing settlement is not modelled.** The column `costs.energa_tariff.settlement_regime` is
already stored so future net-billing support requires calculation and seed additions rather than a
schema rewrite.

## Deposit Coefficient

The default virtual-storage return coefficient is configured once in `paiku.toml` under
`[savings].deposit_coef` (documented default: `0.8`). Per-tenant overrides live in
`tenant.power.vstorage_coef`. Neither `pv.f_energy` nor `pv.f_energa_storage` hardcodes `0.8`; the
effective coefficient is passed from configuration and recorded alongside every exported savings
report.

**Interaction with the validity-predicate fix:** Fixing the inverted `tenant.power` join in
`pv.f_energa_storage` and `app/resources/sql/costs/energa_bills_estimate.sql`
(`valid_from <= hour AND (valid_to IS NULL OR valid_to >= hour)`) changes `sent_to_vstorage` and
`active_energy_excise` whenever a tenant has multiple `tenant.power` rows, which directly feeds this
calculation.

## Twelve-Month Deposit Expiry

Under Article 4.11 of the Polish Renewable Energy Sources Act (Dz. U. 2015 poz. 478), deposited
energy not withdrawn within 12 months expires. Paiku estimates the potential value of forfeited
deposits from cached `pv.energy_age` records and reports it on a **separate labelled line** — it is
never subtracted from the energy saving headline. When `pv.energy_age` has no cached row, the line
reports as unavailable with the reason instead of displaying zero.

## Withdrawal Limit

Polish solidarity and price-freeze statutes (2023 and H1 2024) applied capped prices up to an annual
withdrawal threshold and higher maximum prices above it.

**Assumption:** The threshold is interpreted as applying to *metered grid withdrawal* per scenario,
resetting on 1 January each calendar year. Scenario A (no PV) and Scenario B (with PV) track
cumulative annual withdrawals **independently**, so they cross the threshold on different dates. A
day crossing `freeze_limit_kwh` mid-day is split exactly at the crossing point. A `NULL`
`freeze_limit_kwh` means no limit applied (distinct from `0`).

## Fixed Charges

Subscription (`subcription_fee`), fixed network (`fixed_network_fee`), transitional
(`transitional_fee`), and base capacity (`power_fee`) charges are paid in both scenarios and are
excluded from the energy saving difference.

When a billed period spans multiple tariff periods, `pv.f_energy_bills_compared` splits the bill at
each tariff boundary and apportions fixed per-period charges strictly by each fragment's share of
**days** (never by consumption).

## Capacity-Bracket Effect

Because Poland's capacity fee (*opłata mocowa*) depends on annual grid consumption brackets, a PV
installation can shift a household into a lower bracket. Paiku estimates this effect as a **separate
labelled line** using annual consumption totals and never folds it into the energy saving headline.

## Measured vs Modelled

- **Audited (Rozliczone wg faktur):** Computed by `pv.f_energy_bills_compared` across periods with
  entered bills (`costs.energa_bills`). Actual invoiced amounts (`amount_paid_net`,
  `amount_paid_gross`) can be recorded on every bill for direct comparison.
- **Modelled (Szacowane wg taryf):** Reconstructed daily in SQL
  (`app/resources/sql/costs/modelled_savings.sql`) using `generate_series` joined to
  `costs.energa_tariff`. Days without a matching tariff period are reported as unavailable (`NULL`)
  rather than priced at a neighbouring period's rate.

The `/dashboard/gain` page always reports the count of audited days, modelled days, and unavailable
days, and runs a divergence check comparing modelled daily totals against audited bills.

## Tariff Seed Provenance

Historical Polish Energa G11 periods ship in `costs/tariffs_seed.json` and are loaded via
`flask data load_tariffs`. No runtime scraper or remote tariff fetch exists anywhere in paiku.
Every entry records `source`, `source_url`, `confidence` (`assumed` or `confirmed`), and
`vat_reasoning` (including the 2022 VAT reduction from 23% to 5% and return to 23% in 2023).
User-entered or confirmed rows are marked `source = 'user'` and are never overwritten by subsequent
seed runs.
