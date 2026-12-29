-- Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
--
-- This program is free software: you can redistribute it and/or modify
-- it under the terms of the GNU Affero General Public License as published
-- by the Free Software Foundation, either version 3 of the License, or
-- (at your option) any later version.
--
-- This program is distributed in the hope that it will be useful,
-- but WITHOUT ANY WARRANTY; without even the implied warranty of
-- MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
-- GNU Affero General Public License for more details.
--
-- You should have received a copy of the GNU Affero General Public License
-- along with this program. If not, see <https://www.gnu.org/licenses/>.
--
-- Set-based daily net-metering savings reconstruction using exact NUMERIC decimals.
-- Tracks cumulative annual grid withdrawal independently for:
--   Scenario A (no PV):   total consumed load
--   Scenario B (with PV): consumed_from_energa (net grid withdrawal after self-consumption & virtual storage)
-- Days crossing freeze_limit_kwh mid-day are split precisely at the crossing point.
-- Days with no matching tariff period report NULL costs (never priced at a neighbour's rate).
WITH date_spine AS (
	SELECT gs::date AS day
	FROM generate_series(
		CAST(:period_start AS date),
		CAST(:period_end AS date),
		INTERVAL '1 day'
	) AS gs
)
, daily_energy AS (
	SELECT
		DATE_TRUNC('day', e.hour)::date AS day,
		COUNT(*) AS hour_rows,
		COALESCE(SUM(e.pv_produced), 0)::numeric AS pv_produced,
		COALESCE(SUM(e.self_consumed), 0)::numeric AS self_consumed,
		COALESCE(SUM(e.consumed_from_storage), 0)::numeric AS consumed_from_storage,
		COALESCE(SUM(e.consumed), 0)::numeric AS consumed_nopv,
		COALESCE(SUM(e.consumed_from_energa), 0)::numeric AS consumed_pv
	FROM pv.energy e
	WHERE e.tenant_id = :tenant_id
		AND e.hour >= CAST(:period_start AS date)::timestamp
		AND e.hour < (CAST(:period_end AS date) + 1)::timestamp
	GROUP BY 1
)
, joined AS (
	SELECT
		d.day,
		EXTRACT(YEAR FROM d.day)::int AS cal_year,
		COALESCE(de.hour_rows, 0) > 0 AS has_energy,
		COALESCE(de.pv_produced, 0)::numeric AS pv_produced,
		COALESCE(de.self_consumed, 0)::numeric AS self_consumed,
		COALESCE(de.consumed_from_storage, 0)::numeric AS consumed_from_storage,
		COALESCE(de.consumed_nopv, 0)::numeric AS kwh_nopv,
		COALESCE(de.consumed_pv, 0)::numeric AS kwh_pv,
		et.id AS tariff_id,
		et.settlement_regime,
		et.source AS tariff_source,
		et.confidence AS tariff_confidence,
		et.vat,
		et.freeze_limit_kwh,
		(
			COALESCE(et.active_energy_price, 0)::numeric
			+ COALESCE(et.variable_network_fee, 0)::numeric
			+ COALESCE(et.quality_fee, 0)::numeric
			+ COALESCE(et.oze_fee, 0)::numeric
			+ COALESCE(et.cogeneration_fee, 0)::numeric
		) AS base_unit_rate,
		(
			COALESCE(et.over_limit_energy_price, et.active_energy_price, 0)::numeric
			+ COALESCE(et.over_limit_distribution_price, et.variable_network_fee, 0)::numeric
			+ COALESCE(et.quality_fee, 0)::numeric
			+ COALESCE(et.oze_fee, 0)::numeric
			+ COALESCE(et.cogeneration_fee, 0)::numeric
		) AS over_unit_rate
	FROM date_spine d
	LEFT JOIN daily_energy de ON de.day = d.day
	LEFT JOIN LATERAL (
		SELECT t.*
		FROM costs.energa_tariff t
		WHERE t.tenant_id = :tenant_id
			AND t.valid_from::date <= d.day
			AND (t.valid_to IS NULL OR t.valid_to::date >= d.day)
		ORDER BY t.valid_from DESC, t.id DESC
		LIMIT 1
	) et ON TRUE
)
, cumulative AS (
	SELECT
		j.*,
		COALESCE(SUM(j.kwh_nopv) OVER (
			PARTITION BY j.cal_year
			ORDER BY j.day
			ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
		), 0)::numeric AS prev_cum_nopv,
		COALESCE(SUM(j.kwh_pv) OVER (
			PARTITION BY j.cal_year
			ORDER BY j.day
			ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
		), 0)::numeric AS prev_cum_pv
	FROM joined j
)
, tier_split AS (
	SELECT
		c.*,
		CASE
			WHEN c.freeze_limit_kwh IS NULL THEN c.kwh_nopv
			ELSE GREATEST(0::numeric, LEAST(c.kwh_nopv, c.freeze_limit_kwh - c.prev_cum_nopv))
		END AS nopv_under_kwh,
		CASE
			WHEN c.freeze_limit_kwh IS NULL THEN 0::numeric
			ELSE c.kwh_nopv - GREATEST(0::numeric, LEAST(c.kwh_nopv, c.freeze_limit_kwh - c.prev_cum_nopv))
		END AS nopv_over_kwh,
		CASE
			WHEN c.freeze_limit_kwh IS NULL THEN c.kwh_pv
			ELSE GREATEST(0::numeric, LEAST(c.kwh_pv, c.freeze_limit_kwh - c.prev_cum_pv))
		END AS pv_under_kwh,
		CASE
			WHEN c.freeze_limit_kwh IS NULL THEN 0::numeric
			ELSE c.kwh_pv - GREATEST(0::numeric, LEAST(c.kwh_pv, c.freeze_limit_kwh - c.prev_cum_pv))
		END AS pv_over_kwh
	FROM cumulative c
)
, priced AS (
	SELECT
		ts.day,
		ts.has_energy,
		ts.pv_produced,
		ts.self_consumed,
		ts.consumed_from_storage,
		ts.kwh_nopv,
		ts.kwh_pv,
		ts.tariff_id,
		ts.settlement_regime,
		ts.tariff_source,
		ts.tariff_confidence,
		ts.vat,
		ts.freeze_limit_kwh,
		ts.nopv_under_kwh,
		ts.nopv_over_kwh,
		ts.pv_under_kwh,
		ts.pv_over_kwh,
		(ts.tariff_id IS NULL) AS tariff_missing,
		CASE
			WHEN NOT ts.has_energy OR ts.tariff_id IS NULL THEN NULL::numeric
			ELSE (ts.nopv_under_kwh * ts.base_unit_rate + ts.nopv_over_kwh * ts.over_unit_rate)
		END AS cost_without_pv_net,
		CASE
			WHEN NOT ts.has_energy OR ts.tariff_id IS NULL THEN NULL::numeric
			ELSE (ts.pv_under_kwh * ts.base_unit_rate + ts.pv_over_kwh * ts.over_unit_rate)
		END AS cost_with_pv_net,
		(1::numeric + COALESCE(ts.vat, 0)::numeric / 100::numeric) AS vat_mult
	FROM tier_split ts
)
SELECT
	day,
	has_energy,
	pv_produced,
	self_consumed,
	consumed_from_storage,
	kwh_nopv,
	kwh_pv,
	tariff_id,
	settlement_regime,
	tariff_source,
	tariff_confidence,
	vat,
	freeze_limit_kwh,
	nopv_under_kwh,
	nopv_over_kwh,
	pv_under_kwh,
	pv_over_kwh,
	tariff_missing,
	cost_without_pv_net,
	cost_with_pv_net,
	CASE WHEN cost_without_pv_net IS NULL THEN NULL::numeric ELSE cost_without_pv_net * vat_mult END AS cost_without_pv_gross,
	CASE WHEN cost_with_pv_net IS NULL THEN NULL::numeric ELSE cost_with_pv_net * vat_mult END AS cost_with_pv_gross,
	CASE WHEN cost_without_pv_net IS NULL THEN NULL::numeric ELSE (cost_without_pv_net - cost_with_pv_net) END AS saving_net,
	CASE WHEN cost_without_pv_net IS NULL THEN NULL::numeric ELSE (cost_without_pv_net - cost_with_pv_net) * vat_mult END AS saving_gross
FROM priced
ORDER BY day ASC
