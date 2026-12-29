## Context

See proposal.md — Why. What the calculation has to work with, and what is missing.

### The quantities already exist

`pv.energy` (`app/models/pv.py:74-96`), per hour per tenant:

| Column | Meaning |
| --- | --- |
| `pv_produced` | production from SolarEdge |
| `self_consumed` | produced and consumed directly |
| `en_stored` | production deposited into virtual storage, after the return coefficient |
| `consumed_from_storage` | withdrawn from virtual storage |
| `consumed_from_energa` | purchased from the grid |
| `in_storage` | the deposit balance at the end of the hour |

`pv.energa_storage` is the virtual-storage FIFO state machine, with explicit branches for contracts
before and after 1 April 2022 (`f_energa_storage.ddl.sql:39`, `:61`, `:85`). `pv.energy_age`
(`app/models/pv.py:108-116`) holds `selected_date`, `in_storage`, `ts_first_wh` — the age of the oldest
deposited energy, which is what the twelve-month expiry is computed from. `pv.energy_storage_daily`
(`app/models/pv.py:98-105`) holds `energy_stored`, `energy_consumed`, `storage_end_of_day`.

So: scenario-with-PV is `consumed_from_energa × price`. Scenario-without-PV is
`(self_consumed + consumed_from_storage + consumed_from_energa) × price`, which is exactly the
exploration in `.context/notes/Symulacja kosztów energii z PV.md`.

### The deposit coefficient is a constant in three places

- `setup/db/functions/pv/f_energy.ddl.sql:24` — `0.8 * en.produced AS en_stored`, in SQL.
- `app/profile.py:293` — `vstorage_coef = 0.8 if peak_value < 10.0 else 0.7`, chosen by installation
  peak power.
- `setup/db/functions/pv/f_energa_storage.ddl.sql` — the state machine itself.

The 0.8 is the net-metering return rate; the 0.7 is a *different* assumption about how much of a
larger installation's output is self-consumed rather than deposited. They are conflated in a way that
makes the coefficient look like a property of the PV system when it is a property of the settlement
regime.

### The orphan gain function

`setup/db/functions/pv/f_energy_bills_compared.ddl.sql`, 77 lines, no caller:

```text
line 31-34   joins bills x tenant.power x costs.energa_tariff on overlapping windows
line 46      per_period_costs  = periods_count * (subcription_fee + fixed_network_fee
                                   + transitional_fee + power_fee)
line 47-48   per_energy_costs  = consumed_from_energa * (active_energy_price
                                   + variable_network_fee + quality_fee)
                                 + COALESCE(positive_balance_sum, consumed_from_energa)
                                   * (oze_fee + cogeneration_fee)
line 52-53   combined_costs    -> costs = (1 + vat/100) * combined_costs
line 56-63   period_consumed   = SUM(e.consumed) over pv.f_energy(tenant) within the bill window
line 68-69   pv_net_gain = nopv_per_energy_costs - per_energy_costs
             pv_gain      = (1 + vat/100) * pv_net_gain
line 74      nopv_per_energy_costs = period_consumed * (all five per-kWh fees)
```

Two defects beyond the unused status: the tariff join at lines 32-33 requires the tariff to span the
whole bill period, so any period crossing a rate change matches nothing; and line 56-63 re-invokes
`pv.f_energy` — three full materialisations and two full joins over the tenant's history — once per
bill row.

### The tariff table

`costs.energa_tariff` (`app/models/costs.py:68-92`) already models the Polish tariff structure:

- per-kWh: `active_energy_price`, `variable_network_fee`, `quality_fee`, `oze_fee`,
  `cogeneration_fee`
- per-period: `subcription_fee` [sic], `fixed_network_fee`, `transitional_fee`, `power_fee`
- `vat`
- `valid_from` / `valid_to`

What it has no column for: which settlement regime the period belongs to; whether the period is subject
to a withdrawal freeze limit and what the over-limit rate is; what deposited energy is worth; where any
of these numbers came from; and whether they are confirmed or assumed. The last two matter more than
they sound — see Risks.

### What the exploration in `.context/notes` established

`Symulacja kosztów energii z PV.md` is a conversation with a large model that produced two
implementations. Its substantive content, which this design takes:

- The comparison is scenario A (no installation: the whole load is purchased) against scenario B (actual:
  only `consumed_from_energa` is purchased).
- Deposit withdrawal is free to the user; the cost is the surrendered surplus.
- Net-metering: 1 kWh fed in returns 0.8 kWh of credit.
- **Limits apply to energy withdrawn from the grid**, so self-consumption does not consume the limit and
  the installation genuinely helps stay under it. This makes the annual cumulative withdrawal per
  scenario a real input, not a detail.
- The Polish rate environment over the covered years is not monotonic: an anti-inflation measure
  (February 2022) reduced VAT from 23% to 5%; a solidarity measure (2023) froze prices up to a 2,000 kWh
  annual withdrawal with a maximum price above it; 2024 continued a freeze for the first half with a
  1,500 kWh limit, then a price cap of 500 zł/MWh net from July. The tax component alone moved twice.
- Fixed charges are paid in both scenarios and therefore cancel; the capacity charge could reduce the
  installation's bracket, a second-order effect.
- The exploration's own code offers both a hosted-JSON refresh and a scraper, and correctly notes that
  scraping a price table is fragile and can fail silently with wrong figures.

### Why net-metering only

The decision for this change is net-metering only. `pv.f_energa_storage` already carries the pre- and
post-April-2022 legal branches, so the data model is there; what would change is the *settlement* half —
net-billing credits money for exported energy at the market reference price rather than crediting a
deposit, and the two produce different curves. Modelling net-billing now would produce numbers the
majority of the tenant's history cannot support, which is worse than not modelling it.

The regime is therefore a stored field on the tariff period rather than a constant, so adding it later
is a data and calculation change, not a schema rewrite.

## Goals / Non-Goals

**Goals:**

- A cumulative "saved so far" figure, in currency, with a stated method and a stated confidence.
- Two clearly distinguished figures: measured against an entered bill, and modelled from history.
- Tariff history that is versioned, sourced, and correct for the period rather than for today.
- Net-metering modelled explicitly: the deposit coefficient, the twelve-month expiry, and the annual
  withdrawal limit.
- No money figure presented without saying how it was derived.

**Non-Goals:**

- Net-billing settlement. Net-metering only.
- Tax advice, or a claim that any figure is what a tax authority would accept. The bill is the
  authority; this is an estimate of what the bill would have been.
- Forecasting. Savings accrue; they are not extrapolated. The page shows what has happened.
- Replacing the bill entry form. It gains monetary fields; it does not become a full invoicing system.
- Correcting the Polish tax law as described in the exploration. The seed file records what the project
  believes and marks it as assumed or confirmed. Where it is wrong, the user corrects it — which is the
  point of storing provenance.
- Optimising the daily reconstruction beyond writing it as one set-based statement. Its cost is
  bounded by `dashboard-performance`'s budget work.

## Decisions

### Two figures, never conflated

**Chosen**: an audited figure per bill period and a modelled figure over history, each labelled, each
with its own provenance.

**Why both**: they answer different questions and each can be checked against the other. The audited
figure uses what the user actually paid — it is a closed calculation. The modelled figure covers the
days between bills, which is most of the time, and is an open calculation whose accuracy depends on the
tariff data. A user who reconciles their own invoice against a headline number should be able to, and
should be able to see when the headline is modelled.

**Rejected — one figure**: whichever way it is computed, a single number would be either wrong for the
unbilled periods or unauditable against the invoice.

### Tariff data with provenance, seeded from a version-controlled file

**Chosen**: extend `costs.energa_tariff` with `settlement_regime`, `feed_in_value`,
`freeze_limit_kwh`, `over_limit_energy_price`, `over_limit_distribution_price`, `source`, `source_url`,
`confidence` (`assumed` | `confirmed`), and `valid_to` as today. Ship
`costs/tariffs_seed.json` with the periods the project believes, each carrying its provenance, and a
seed command that loads it without overwriting a period the user has edited.

**Rejected — the remote JSON refresh and the scraper from the exploration.**

- *Remote JSON*: adds a network dependency and a supply-chain surface to a regulated price list, for a
  dataset that changes about once a year. An annual edit is cheaper than the failure mode.
- *Scraping*: the exploration itself says the page layouts change and the failure mode is wrong money
  rather than an error. A wrong savings figure is the one output this capability exists not to produce.

**Why provenance rather than just the number**: a rate with no source is a number a user cannot
evaluate, and the UI's confidence indicator is meaningless unless the confidence is stored. And once a
figure has been shown to a user, silently correcting the rate would change a number they have already
seen — so a seeded period that the user has edited must not be overwritten.

### Split a bill period at tariff boundaries

**Chosen**: a bill period spanning two tariff periods is split at the boundary; each fragment is priced
with the tariff in force; fixed per-period charges are apportioned by the fragment's share of the
period's days; the fragments sum to the bill's figure.

**Rejected — prorating by consumption**, which is what the arithmetic would suggest.

**Because a fixed charge per billing period does not accrue with consumption.** Prorating
`power_fee` by kilowatt-hours would give the tariff-change fragment a share of the capacity charge that
has no meaning. Days are the right basis for a charge that exists per period, and saying so is more
honest than a smoother-looking split.

### Value the twelve-month expiry, and report it separately rather than netting it

**Chosen**: the value of deposited energy that expired unused is computed and reported as its own line,
alongside the gross saving.

**Reasoning**: under net-metering, energy deposited and never withdrawn within twelve months is lost.
A cumulative saving that ignores it is real money, but it is not money received — the user has a bank
of credit that quietly emptied. Reporting it as a separate line says both things at once: this is what
you saved, and this is what you forfeited.

**Rejected — subtracting it from the saving.** The user did not lose the saving; the saving was smaller
for a reason. A single number hides which.

### Model the withdrawal limit cumulatively, per scenario

**Chosen**: the annual cumulative grid withdrawal is tracked separately for the scenario with the
installation and the scenario without, each against that period's limit, with the over-limit rate applied
to the portion above it.

**This is the least obvious decision here and the most consequential.** The limit applies to energy
*withdrawn from the grid*. Scenario A withdraws the entire load; scenario B withdraws only
`consumed_from_energa`. So the two scenarios cross the limit at very different points in the year, and
a calculation that applies one limit decision to both, or applies it per day in isolation, gets the
saving materially wrong in exactly the years when the limits applied.

**The consequence for the two scenarios must be stated**: this assumes the limit measures metered
withdrawal rather than metered consumption. The exploration reaches this reading explicitly, and it is
recorded as an assumption on the page with a link to the assumption list — not silently.

### Exclude fixed charges from the difference, and say why

**Chosen**: `subcription_fee`, `fixed_network_fee`, `transitional_fee` and `power_fee` are shown
individually as "paid in both scenarios" and excluded from the saving, with the exclusion stated where
the figure appears.

**The qualification**: the capacity charge is bracket-based on annual consumption, so an installation
that reduces consumption can move the household into a lower bracket and save part of it. That is a
real effect and it is modelled, but as a separate line rather than folded into the energy saving —
because it depends on the bracket table, which is a different dataset from the energy rates, and
omitting it silently would understate the saving.

**No currency library**: formatted with the locale already configured for the application
(`Flask-Babel` is already a dependency), alongside `print_kWh`. Adding a dependency to format a number
is not a trade worth making.

### Compute the daily reconstruction in SQL

**Chosen**: `generate_series` over the daily energy series, joined to the tariff period in force for
each date.

**Rejected — the exploration's pandas approach**: `pandas` and `numpy` are not in `requirements.txt`;
the data is already in PostgreSQL in the exact shape needed; and the per-day loop in Python is what
`sync_energy_storage_daily` does today, which `dashboard-performance` is removing for exactly this
reason. Writing it in SQL keeps one implementation of the arithmetic.

### The deposit coefficient becomes configuration, and the two 0.8s stop being conflated

**Chosen**: the net-metering return coefficient is a settlement parameter with 0.8 as its documented
default, read from configuration. The existing per-tenant `vstorage_coef` keeps its meaning but is
renamed in intent: it is a *behavioural* estimate of how much of a larger installation's output is
deposited rather than self-consumed, not the settlement rate.

**Why this matters**: `f_energy.ddl.sql:24` hardcodes `0.8 * en.produced` while `profile.py:293` sets
0.8 or 0.7 per tenant. Two different meanings, one number, and the SQL one is unreachable from
configuration. Making the settlement rate a parameter lets the calculation state its assumption.

### `/dashboard/gain` is the headline page, and the sidenav entry stops 404ing

**Chosen**: implement `/dashboard/gain` as a first-class page. The cumulative saving is the headline;
per-period detail, the expired-deposit line and the assumptions sit below it.

**Why it is a headline and not a chart page**: a user opening "Zyski" wants one number. A cumulative
savings curve is evidence for it, not the answer.

## Risks / Trade-offs

- **The tariff data may be wrong, and a wrong tariff produces a confidently wrong savings figure** →
  this is the central risk and it is why provenance and a confidence marker are stored and shown, why
  the seed file is a reviewable artefact rather than a constant, and why the audited figure exists as a
  cross-check. It is stated plainly on the page: this is an estimate; here is where each rate came from
  and here is what is still assumed.
- **Modelled figures cover the unbilled periods and are therefore the majority of the answer** → the
  page states the split explicitly — how many days are audited and how many are modelled — rather than
  presenting one total.
- **The limit reading is an interpretation** → recorded as an assumption with the reasoning, and shown
  on the page. If the interpretation is wrong, the years it affects are the years with a limit, and
  their figures are flagged.
- **Fixing the tariff join changes previously-produced figures** → `f_energy_bills_compared` was never
  called, so there are no previous figures to contradict. The `dashboard-performance` validity-predicate
  fix *does* change `sent_to_vstorage` and `active_energy_excise`, which feed this calculation; that
  interaction is called out in both changes.
- **Twelve-month expiry accounting depends on `pv.energy_age`, which the storage page only reads from
  cache and silently substitutes yesterday's value for** (`app/dashboard.py:194-211`) →
  `dashboard-performance` owns the staleness fix; this change must not build a valuation on a value
  that may be a day stale, so it consumes the cached value and its age, and says so.
- **Recalculating history when a tariff is corrected changes numbers already shown** → corrections are
  versioned; the page records the tariff version each figure was computed with, and a corrected tariff
  triggers recomputation rather than silently patching.
- **Adding monetary columns to a table in a multi-tenant schema needs care** → the migration adds
  nullable columns with no default, so existing rows stay valid and the audited figure is simply absent
  for periods where no bill has been entered.
- **`generation_type` precision**: amounts are stored as exact numeric, never floating point. A
  savings figure that is off by a rounding error is not worth having, and float arithmetic over
  thousands of hourly rows accumulates exactly that.

## Migration Plan

1. Add the tariff columns and the monetary bill columns. Nullable, no defaults — no existing row
   changes meaning.
2. Ship the seed file with provenance and a load command that does not overwrite user-edited periods.
   Load it and record how many periods are `assumed` and how many are `confirmed`.
3. Bring `pv.f_energy_bills_compared` into use with the tariff-boundary split and a bounded
   `period_consumed` that does not re-invoke `pv.f_energy` per bill row. Verify against one bill whose
   period the user can check by hand.
4. Implement the daily modelled reconstruction as one set-based statement. Compare its total against the
   audited total for the billed periods; a divergence outside the stated tolerance is a defect in one of
   the two, and finding it is the point of running both.
5. Implement `/dashboard/gain`, the currency formatter and the chart endpoint behind a feature flag,
   and compare the page's figures against a hand calculation for one month.
6. Enable the feature flag once the comparison in step 4 holds across every tenant.
7. Record the assumptions and their provenance in `docs/SAVINGS.md` and on the page itself.

Rollback is the feature flag. No migration in this change alters a stored energy quantity, and the
tariff and monetary columns are additive, so the database is unchanged by turning the feature off.

## Open Questions

None. The five decisions that could reasonably have gone another way — two figures rather than one, a
seed file rather than a remote refresh or a scraper, days rather than consumption for the split, a
separate expiry line rather than a netting, and SQL rather than a dataframe library — are settled above,
and none changes the specs or the task breakdown.
