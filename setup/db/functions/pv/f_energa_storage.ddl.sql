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
DROP FUNCTION IF EXISTS pv.f_energa_storage(f_tenant_id INT);
DROP FUNCTION IF EXISTS pv.f_energa_storage(INT, FLOAT8);

CREATE OR REPLACE FUNCTION pv.f_energa_storage(f_tenant_id INT, f_deposit_coef FLOAT8 DEFAULT NULL)
RETURNS TABLE ("hour" timestamp, produced float4, consumed float4, period_produced float4, period_consumed float4, acc_produced float4, acc_consumed float4, in_storage float4, consumed_from_storage float4, consumed_from_energa float4, rn int4, tenant_id int4)
AS $$
--
	WITH RECURSIVE calc AS (
		(
			( -- take initial status from source data
				SELECT
					hour,
					produced,
					consumed,
					produced AS period_produced,
					consumed AS period_consumed,
					produced AS acc_produced,
					consumed AS acc_consumed,
					0.0::real AS in_storage,
					0.0::real AS consumed_from_storage,
					consumed::real AS consumed_from_energa,
					1::int AS rn,
					f_tenant_id AS tenant_id
				FROM (SELECT "hour", produced, consumed, rn FROM pv.f_energa_combined(f_tenant_id) LIMIT 1) AS from_energa
			)
		UNION ALL -- simply get all that we already have pre-calculated
			( SELECT es.hour, es.produced, es.consumed, es.produced, es.consumed, es.produced, es.consumed, es.in_storage, es.consumed_from_storage, es.consumed_from_energa, es.rn, es.tenant_id FROM pv.energa_storage es WHERE es.tenant_id = f_tenant_id OFFSET 1 )
		)
	UNION ALL
		SELECT
			from_energa.hour,
			from_energa.produced,
			from_energa.consumed,
			CASE WHEN b.period_start = from_energa.hour THEN from_energa.produced ELSE c.period_produced + from_energa.produced END AS period_produced,
			CASE WHEN b.period_start = from_energa.hour THEN from_energa.consumed ELSE c.period_consumed + from_energa.consumed END AS period_consumed,
			c.acc_produced + from_energa.produced AS acc_produced,
			c.acc_consumed + from_energa.consumed AS acc_consumed,
			-- BEGIN in_storage
			CASE
				WHEN from_energa.hour < '4/1/2022' -- change of OZE act published on 10/29/2021
				THEN
					CASE
						WHEN COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced) >= c.period_consumed + from_energa.consumed
						THEN COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced) - c.period_consumed + from_energa.consumed
						ELSE 0
					END
				ELSE
					CASE
						WHEN from_energa.produced >= from_energa.consumed
						THEN c.in_storage + COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(from_energa.produced - from_energa.consumed)
						WHEN c.in_storage >= (from_energa.consumed - from_energa.produced)
						THEN c.in_storage - from_energa.consumed + from_energa.produced
						ELSE 0
					END
				END
			AS in_storage,
			-- BEGIN consumed_from_storage
			CASE
				WHEN from_energa.hour < '4/1/2022'
				THEN
					CASE
						WHEN COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced) >= c.period_consumed + from_energa.consumed
						THEN c.period_consumed + from_energa.consumed
						ELSE COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced)
					END
				ELSE
					CASE
						WHEN from_energa.produced >= from_energa.consumed
						THEN 0
						WHEN c.in_storage >= (from_energa.consumed - from_energa.produced)
						THEN from_energa.consumed - from_energa.produced
						ELSE c.in_storage
					END
				END
			AS consumed_from_storage,
			-- BEGIN consumed_from_energa
			CASE
				WHEN from_energa.hour < '4/1/2022'
				THEN
					CASE
						WHEN COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced) >= c.period_consumed + from_energa.consumed
						THEN 0
						ELSE (c.period_consumed + from_energa.consumed) - COALESCE(p.vstorage_coef, f_deposit_coef, 0)::real*(c.period_produced + from_energa.produced)
					END
				ELSE
					CASE
						WHEN (from_energa.produced >= from_energa.consumed)
						  OR (c.in_storage >= (from_energa.consumed - from_energa.produced))
							THEN 0
						ELSE from_energa.consumed - from_energa.produced
					END
				END
			AS consumed_from_energa,
			from_energa.rn::int AS rn,
			f_tenant_id AS tenant_id
		FROM ( SELECT "hour", produced, consumed, rn FROM pv.f_energa_combined(f_tenant_id)
			OFFSET ( SELECT COUNT(*) FROM pv.energa_storage WHERE tenant_id = f_tenant_id ) ) AS from_energa
		INNER JOIN calc c ON (c.rn + 1) = from_energa.rn
		LEFT JOIN tenant.power p ON p.tenant_id = f_tenant_id
			AND p.valid_from <= from_energa.hour
			AND (p.valid_to IS NULL OR p.valid_to >= from_energa.hour)
		LEFT JOIN costs.energa_bills b
			ON b.tenant_id = f_tenant_id
			AND b.period_start <= from_energa.hour
			AND from_energa.hour < b.period_end
	)
	SELECT * FROM calc
--
$$
LANGUAGE SQL;
