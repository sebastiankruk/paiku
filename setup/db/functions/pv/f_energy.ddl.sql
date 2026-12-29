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
DROP FUNCTION IF EXISTS pv.f_energy(INT);
DROP FUNCTION IF EXISTS pv.f_energy(INT, FLOAT8);

CREATE OR REPLACE FUNCTION pv.f_energy(f_tenant_id INT, f_deposit_coef FLOAT8 DEFAULT NULL)
RETURNS TABLE (hour timestamp, pv_produced float4, en_sent float4, en_received float4, self_consumed float4, consumed float4, en_stored float8, in_storage float4, consumed_from_storage float4, consumed_from_energa float4, tenant_id int4)
AS $$
	WITH cte_solaredge AS (
		SELECT
			DATE_TRUNC('HOUR', se.ts) AS hour,
			SUM(COALESCE(se.value, 0)) AS produced
		FROM pv.solaredge se
		WHERE se.tenant_id = f_tenant_id
		GROUP BY 1
	)
	, cte_energa_storage AS (
		SELECT *
		FROM pv.energa_storage
		WHERE tenant_id = f_tenant_id
	)
	SELECT
		hour,
		COALESCE(se.produced, 0) AS pv_produced,
		COALESCE(en.produced, 0) AS en_sent,
		COALESCE(en.consumed, 0) AS en_received,
		COALESCE(se.produced, 0) - COALESCE(en.produced, 0) AS self_consumed,
		COALESCE(en.consumed, 0) + COALESCE(se.produced, 0) - COALESCE(en.produced, 0) AS consumed,
		COALESCE(f_deposit_coef, p.vstorage_coef, 0)::float8 * COALESCE(en.produced, 0) AS en_stored,
		COALESCE(es.in_storage, 0) AS in_storage,
		COALESCE(es.consumed_from_storage, 0) AS consumed_from_storage,
		COALESCE(es.consumed_from_energa, 0) AS consumed_from_energa,
		f_tenant_id AS tenant_id
	FROM cte_solaredge se
	FULL JOIN pv.f_energa_combined(f_tenant_id) en USING (hour)
	FULL JOIN cte_energa_storage es USING (hour)
	LEFT JOIN LATERAL (
		SELECT tp.vstorage_coef
		FROM tenant.power tp
		WHERE tp.tenant_id = f_tenant_id
			AND tp.valid_from <= hour
			AND (tp.valid_to IS NULL OR tp.valid_to >= hour)
		ORDER BY tp.valid_from DESC
		LIMIT 1
	) p ON TRUE
	ORDER BY 1 DESC
$$
LANGUAGE SQL;
