## Why

paiku's stated purpose in `README.md` is "Tracking production (with SolarEdge) and consumption (from
Energa) of energy with photovoltaic installation" — and it does that. What it cannot answer is the
question a person with a photovoltaic installation actually asks: **how much has this saved me?**

There is a navigation entry for it. `app/templates/_i/sidenav_dash.html:15-18` links to "Zyski", which
routes to `GET /dashboard/gain`, and `app/dashboard.py:301-305` is:

```python
@BP.route('/gain', methods=['GET'])
@login_required
def gain():
  from flask import abort
  abort(404)
```

A menu item that 404s. The arithmetic exists and has existed: `setup/db/functions/pv/f_energy_bills_compared.ddl.sql`
is a 77-line function computing exactly this — `nopv_per_energy_costs`, `per_energy_costs`,
`pv_net_gain = nopv_per_energy_costs - per_energy_costs`, `pv_gain = (1 + vat/100) * pv_net_gain` — and
no query resource, route or model method calls it. It also cannot be called as written: its tariff join
(`f_energy_bills_compared.ddl.sql:31-34`) requires `valid_from <= period_start AND (valid_to IS NULL OR
valid_to >= period_end)`, so any bill whose period spans a tariff change matches nothing, and its
`INNER JOIN tenant.power` drops any bill from a tenant with no power row.

The tariff table stores rates but nothing ever multiplies them by anything. `costs/bills.html:143-163`
displays quantities and zones and **no money at all**. There is no cumulative figure, no chart, no feed-in
valuation, no expiry accounting, and no monetary formatting — `app/fn.py:114-119` has `print_kWh` for
energy and nothing for currency.

Underneath, the quantities the calculation needs are already correct. `pv.energy` carries
`en_stored`, `self_consumed`, `consumed_from_storage`, `consumed_from_energa` and `in_storage` per hour;
`pv.energa_storage` models the virtual storage as a FIFO state machine with separate branches for
contracts before and after 1 April 2022; `pv.energy_age` tracks how long deposited energy has been
held. The net-metering regime — 1 kWh fed in returns 0.8 kWh of credit, and that credit expires after
twelve months — is what `pv.f_energa_storage` already implements. The missing piece is money, and the
knowledge of what a kilowatt-hour was worth on a given day.

## What Changes

- A savings calculation that answers the question two ways, because they are different questions and
  must not be confused: an **audited** figure per bill period, computed from the bill the user entered
  and the tariff in force, and a **modelled** figure reconstructed daily from historical tariff
  periods. The interface labels which is which and never presents a modelled figure as a measured one.
- The orphan gain function is brought into use, and its join is fixed to handle a bill period that
  spans a tariff change by splitting the period at the tariff boundary and prorating.
- The tariff table becomes a versioned, sourced dataset rather than a set of hand-entered rates: each
  tariff period gains a settlement regime, the components it does and does not define, an annual
  withdrawal freeze limit with its over-limit rate, a feed-in value, and provenance recording where the
  figure came from and whether it is confirmed or assumed. A version-controlled seed file ships the
  periods the project can vouch for, and the user can correct them.
- Net-metering is modelled explicitly: the 0.8 deposit return becomes a settlement parameter read from
  configuration instead of the constant `0.8` that appears in
  `setup/db/functions/pv/f_energy.ddl.sql:24` and `app/profile.py:293`, and the twelve-month credit
  expiry is valued, because under net-metering an unused deposit is money thrown away and a savings
  figure that ignores it overstates the return.
- Annual withdrawal freeze limits are modelled per scenario. The limit applies to energy withdrawn from
  the grid, so the scenario without a photovoltaic installation reaches it far sooner — which means the
  saving is larger than a naive calculation and must be computed cumulatively per year, not per day in
  isolation.
- Fixed per-period charges are identified as cancelling out between the two scenarios and are excluded
  from the difference, with that reasoning stated where the figure is shown rather than left implicit.
- `/dashboard/gain` is implemented, replacing the 404, and the figure the project exists to produce —
  a cumulative "saved so far" — is the headline on it.
- Costs over time are charted, reusing the existing chart endpoint pattern, with a cumulative savings
  curve and a per-period breakdown.
- Currency is formatted as a locale-aware amount, with a dedicated formatter alongside the existing
  energy formatter.
- The bill form gains the monetary fields needed to compare an estimate against what was actually paid,
  so the estimate can be validated rather than trusted.

## Capabilities

### New Capabilities

- `savings-calculation`: the application computes what the photovoltaic installation has saved, per bill
  period and cumulatively, by comparing a scenario with the installation against a scenario without it
  using the tariff applicable to each period, and states which figures are measured against an entered
  bill and which are modelled.
- `tariff-management`: tariff periods are stored with their settlement regime, their components, their
  limits, their feed-in value and their provenance, seeded from a version-controlled dataset, editable by
  the user, and versioned so that a figure can be recomputed against the rates that were correct for the
  period rather than today's.
- `savings-reporting`: the cumulative and per-period savings figures are presented on a page, charted
  over time, labelled by how they were derived, and exportable.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **New**: tariff provenance and settlement columns with a migration; a version-controlled tariff seed
  file with provenance; savings calculation queries and functions; the `/dashboard/gain` page and its
  templates; a savings chart endpoint; a currency formatter; monetary fields on the bill form;
  `docs/SAVINGS.md` explaining the model, its assumptions and its limits.
- **Changed**: `setup/db/functions/pv/f_energy_bills_compared.ddl.sql` (brought into use and its join
  fixed), `setup/db/functions/pv/f_energy.ddl.sql` and `app/profile.py:293` (the hardcoded 0.8 becomes
  configuration), `app/dashboard.py:301-305` (404 becomes the real page),
  `app/templates/_i/sidenav_dash.html` (the dead entry points at the real page),
  `app/templates/costs/bills.html` and `costs/tariffs.html` (money displayed),
  `app/costs.py` and `app/models/costs.py`.
- **Depends on**: `dashboard-performance` for the daily energy series this calculation aggregates over,
  and for the corrected validity predicate that changes `sent_to_vstorage` and `active_energy_excise`.
  `security-hardening` for tenant scoping on bills and tariffs — without it, the money figures of one
  tenant are readable and writable by another, which for this capability is the whole risk.
- **Explicitly out of scope**: net-billing settlement. Net-metering only, per the decision recorded for
  this change. The regime is a stored field so the other can be added without a schema rewrite.
- **No new runtime dependency**: the daily reconstruction is computed in SQL rather than in a dataframe
  library. The exploration in `.context/notes` used pandas and numpy, neither of which is in
  `requirements.txt`; adding them to compute something the database is already positioned to compute
  would add weight and a second place for the arithmetic to live.
