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
CREATE OR REPLACE FUNCTION pv.f_energy_bills_compared(f_tenant_id INT)
RETURNS TABLE (id int4, zone varchar, period_start timestamp, period_end timestamp, periods_count int4, peak_value float4, vstorage_coef float4, positive_balance_sum float4, consumed_from_vstorage float4, negative_balance_sum float4, sent_to_vstorage float4, consumed_in_total float4, consumed_from_energa float4, stored_in_vstorage float4, active_energy_excise float4, active_energy_price float4, variable_network_fee float4, quality_fee float4, oze_fee float4, cogeneration_fee float4, subcription_fee float4, fixed_network_fee float4, transitional_fee float4, power_fee float4, vat int4, per_period_costs float8, per_energy_costs float4, combined_costs float8, costs float8, period_consumed float4, nopv_per_energy_costs float4, pv_net_gain float4, pv_gain float8)
AS $$
	WITH cte_bills AS (
		SELECT
			eb.id,
			eb.zone,
			eb.period_start,
			eb.period_end,
			eb.periods_count,
			fp.peak_value,
			fp.vstorage_coef,
			eb.positive_balance_sum,
			eb.consumed_from_vstorage,
			eb.negative_balance_sum,
			eb.sent_to_vstorage,
			eb.consumed_in_total,
			eb.consumed_from_energa,
			eb.stored_in_vstorage,
			eb.active_energy_excise,
			GREATEST(1.0, EXTRACT(EPOCH FROM (eb.period_end - eb.period_start)) / 86400.0) AS total_days
		FROM costs.energa_bills eb
		LEFT JOIN LATERAL (
			SELECT tp.peak_value, tp.vstorage_coef
			FROM tenant.power tp
			WHERE tp.tenant_id = f_tenant_id
				AND tp.valid_from <= eb.period_start
				AND (tp.valid_to IS NULL OR tp.valid_to >= eb.period_start)
			ORDER BY tp.valid_from DESC
			LIMIT 1
		) fp ON TRUE
		WHERE eb.tenant_id = f_tenant_id
	)
	-- Split every bill at each overlapping tariff boundary.
	-- Fixed per-period charges are apportioned strictly by fragment day share.
	, cte_fragments AS (
		SELECT
			b.*,
			et.id AS tariff_id,
			et.active_energy_price,
			et.variable_network_fee,
			et.quality_fee,
			et.oze_fee,
			et.cogeneration_fee,
			et.subcription_fee,
			et.fixed_network_fee,
			et.transitional_fee,
			et.power_fee,
			et.vat,
			GREATEST(b.period_start, et.valid_from) AS frag_start,
			LEAST(b.period_end, COALESCE((et.valid_to::date + 1)::timestamp, b.period_end)) AS frag_end,
			COUNT(*) OVER (PARTITION BY b.id) AS frag_count
		FROM cte_bills b
		LEFT JOIN costs.energa_tariff et
			ON et.tenant_id = f_tenant_id
			AND et.valid_from < b.period_end
			AND (et.valid_to IS NULL OR (et.valid_to::date + 1)::timestamp > b.period_start)
	)
	-- Single bounded aggregate over materialized pv.energy for all fragments (no per-bill pv.f_energy call).
	, cte_frag_energy AS (
		SELECT
			f.id,
			f.tariff_id,
			f.frag_start,
			f.frag_end,
			COALESCE(SUM(e.consumed), 0)::numeric AS frag_consumed,
			COALESCE(SUM(e.consumed_from_energa), 0)::numeric AS frag_from_energa,
			COALESCE(SUM(e.en_received), 0)::numeric AS frag_positive_balance
		FROM cte_fragments f
		LEFT JOIN pv.energy e
			ON e.tenant_id = f_tenant_id
			AND e.hour >= f.frag_start
			AND e.hour < f.frag_end
		GROUP BY f.id, f.tariff_id, f.frag_start, f.frag_end
	)
	, cte_bill_energy_totals AS (
		SELECT
			id,
			SUM(frag_consumed) AS bill_consumed,
			SUM(frag_from_energa) AS bill_from_energa,
			SUM(frag_positive_balance) AS bill_positive_balance
		FROM cte_frag_energy
		GROUP BY id
	)
	, cte_frag_costs AS (
		SELECT
			f.*,
			GREATEST(0.0, EXTRACT(EPOCH FROM (f.frag_end - f.frag_start)) / 86400.0) AS frag_days,
			(GREATEST(0.0, EXTRACT(EPOCH FROM (f.frag_end - f.frag_start)) / 86400.0) / f.total_days)::numeric AS day_share,
			fe.frag_consumed,
			bt.bill_consumed,
			CASE
				WHEN f.frag_count = 1 THEN COALESCE(f.consumed_from_energa, 0)::numeric
				WHEN bt.bill_from_energa > 0 THEN COALESCE(f.consumed_from_energa, 0)::numeric * (fe.frag_from_energa / bt.bill_from_energa)
				ELSE COALESCE(f.consumed_from_energa, 0)::numeric * (GREATEST(0.0, EXTRACT(EPOCH FROM (f.frag_end - f.frag_start)) / 86400.0) / f.total_days)::numeric
			END AS eff_from_energa,
			CASE
				WHEN f.frag_count = 1 THEN COALESCE(f.positive_balance_sum, f.consumed_from_energa, 0)::numeric
				WHEN bt.bill_positive_balance > 0 THEN COALESCE(f.positive_balance_sum, f.consumed_from_energa, 0)::numeric * (fe.frag_positive_balance / bt.bill_positive_balance)
				ELSE COALESCE(f.positive_balance_sum, f.consumed_from_energa, 0)::numeric * (GREATEST(0.0, EXTRACT(EPOCH FROM (f.frag_end - f.frag_start)) / 86400.0) / f.total_days)::numeric
			END AS eff_positive_balance,
			CASE
				WHEN f.tariff_id IS NULL THEN NULL::numeric
				ELSE (
					f.periods_count::numeric
					* (GREATEST(0.0, EXTRACT(EPOCH FROM (f.frag_end - f.frag_start)) / 86400.0) / f.total_days)::numeric
					* (COALESCE(f.subcription_fee, 0)::numeric + COALESCE(f.fixed_network_fee, 0)::numeric + COALESCE(f.transitional_fee, 0)::numeric + COALESCE(f.power_fee, 0)::numeric)
				)
			END AS frag_per_period_costs
		FROM cte_fragments f
		INNER JOIN cte_frag_energy fe
			ON fe.id = f.id
			AND fe.tariff_id IS NOT DISTINCT FROM f.tariff_id
			AND fe.frag_start IS NOT DISTINCT FROM f.frag_start
			AND fe.frag_end IS NOT DISTINCT FROM f.frag_end
		INNER JOIN cte_bill_energy_totals bt ON bt.id = f.id
	)
	, cte_frag_priced AS (
		SELECT
			fc.*,
			CASE
				WHEN fc.tariff_id IS NULL THEN NULL::numeric
				ELSE (
					fc.eff_from_energa * (COALESCE(fc.active_energy_price, 0)::numeric + COALESCE(fc.variable_network_fee, 0)::numeric + COALESCE(fc.quality_fee, 0)::numeric)
					+ fc.eff_positive_balance * (COALESCE(fc.oze_fee, 0)::numeric + COALESCE(fc.cogeneration_fee, 0)::numeric)
				)
			END AS frag_per_energy_costs,
			CASE
				WHEN fc.tariff_id IS NULL THEN NULL::numeric
				ELSE (
					fc.frag_consumed * (
						COALESCE(fc.active_energy_price, 0)::numeric
						+ COALESCE(fc.variable_network_fee, 0)::numeric
						+ COALESCE(fc.quality_fee, 0)::numeric
						+ COALESCE(fc.oze_fee, 0)::numeric
						+ COALESCE(fc.cogeneration_fee, 0)::numeric
					)
				)
			END AS frag_nopv_per_energy_costs,
			(1.0 + COALESCE(fc.vat, 0)::numeric / 100.0) AS vat_mult
		FROM cte_frag_costs fc
	)
	, cte_bill_agg AS (
		SELECT
			fp.id,
			MAX(fp.zone) AS zone,
			MIN(fp.period_start) AS period_start,
			MAX(fp.period_end) AS period_end,
			MAX(fp.periods_count) AS periods_count,
			MAX(fp.peak_value) AS peak_value,
			MAX(fp.vstorage_coef) AS vstorage_coef,
			MAX(fp.positive_balance_sum) AS positive_balance_sum,
			MAX(fp.consumed_from_vstorage) AS consumed_from_vstorage,
			MAX(fp.negative_balance_sum) AS negative_balance_sum,
			MAX(fp.sent_to_vstorage) AS sent_to_vstorage,
			MAX(fp.consumed_in_total) AS consumed_in_total,
			MAX(fp.consumed_from_energa) AS consumed_from_energa,
			MAX(fp.stored_in_vstorage) AS stored_in_vstorage,
			MAX(fp.active_energy_excise) AS active_energy_excise,
			(ARRAY_AGG(fp.active_energy_price ORDER BY fp.frag_end DESC NULLS LAST))[1] AS active_energy_price,
			(ARRAY_AGG(fp.variable_network_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS variable_network_fee,
			(ARRAY_AGG(fp.quality_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS quality_fee,
			(ARRAY_AGG(fp.oze_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS oze_fee,
			(ARRAY_AGG(fp.cogeneration_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS cogeneration_fee,
			(ARRAY_AGG(fp.subcription_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS subcription_fee,
			(ARRAY_AGG(fp.fixed_network_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS fixed_network_fee,
			(ARRAY_AGG(fp.transitional_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS transitional_fee,
			(ARRAY_AGG(fp.power_fee ORDER BY fp.frag_end DESC NULLS LAST))[1] AS power_fee,
			(ARRAY_AGG(fp.vat ORDER BY fp.frag_end DESC NULLS LAST))[1] AS vat,
			SUM(fp.frag_per_period_costs) AS per_period_costs,
			SUM(fp.frag_per_energy_costs) AS per_energy_costs,
			SUM(fp.frag_per_period_costs + fp.frag_per_energy_costs) AS combined_costs,
			SUM(fp.vat_mult * (fp.frag_per_period_costs + fp.frag_per_energy_costs)) AS costs,
			MAX(fp.bill_consumed) AS period_consumed,
			SUM(fp.frag_nopv_per_energy_costs) AS nopv_per_energy_costs,
			SUM(fp.frag_nopv_per_energy_costs - fp.frag_per_energy_costs) AS pv_net_gain,
			SUM(fp.vat_mult * (fp.frag_nopv_per_energy_costs - fp.frag_per_energy_costs)) AS pv_gain
		FROM cte_frag_priced fp
		GROUP BY fp.id
	)
	SELECT
		id,
		zone::varchar,
		period_start,
		period_end,
		periods_count,
		peak_value::float4,
		vstorage_coef::float4,
		positive_balance_sum::float4,
		consumed_from_vstorage::float4,
		negative_balance_sum::float4,
		sent_to_vstorage::float4,
		consumed_in_total::float4,
		consumed_from_energa::float4,
		stored_in_vstorage::float4,
		active_energy_excise::float4,
		active_energy_price::float4,
		variable_network_fee::float4,
		quality_fee::float4,
		oze_fee::float4,
		cogeneration_fee::float4,
		subcription_fee::float4,
		fixed_network_fee::float4,
		transitional_fee::float4,
		power_fee::float4,
		vat::int4,
		per_period_costs::float8,
		per_energy_costs::float4,
		combined_costs::float8,
		costs::float8,
		period_consumed::float4,
		nopv_per_energy_costs::float4,
		pv_net_gain::float4,
		pv_gain::float8
	FROM cte_bill_agg
	ORDER BY period_start ASC
$$
LANGUAGE SQL;
