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
DROP FUNCTION IF EXISTS pv.f_get_energy_age(f_tenant_id INT, s_selected_date VARCHAR);
CREATE OR REPLACE FUNCTION pv.f_get_energy_age(f_tenant_id INT, s_selected_date VARCHAR DEFAULT ''::varchar)
RETURNS TABLE (
	selected_date DATE,
	tenant_id INTEGER,
	in_storage FLOAT8,
	ts_first_wh TIMESTAMP
) 
AS $BODY$
DECLARE
    f_selected_date DATE;
BEGIN
    f_selected_date := CASE 
	                     WHEN s_selected_date = ''::varchar THEN NOW()::date
	                     ELSE s_selected_date::date
	                  END;

	RETURN QUERY (SELECT * FROM pv.f_get_energy_age(f_tenant_id, f_selected_date));
END
$BODY$
LANGUAGE plpgsql;

DROP FUNCTION IF EXISTS pv.f_get_energy_age(f_tenant_id INT, f_selected_date DATE);
CREATE OR REPLACE FUNCTION pv.f_get_energy_age(f_tenant_id INT, f_selected_date DATE)
RETURNS TABLE (
	selected_date DATE,
	tenant_id INTEGER,
	in_storage FLOAT8,
	ts_first_wh TIMESTAMP
) 
AS $BODY$
DECLARE
	v_max_recursion INT := 10000; -- Safety limit
BEGIN

	-- Check if result already cached
	IF NOT EXISTS (SELECT 1 FROM pv.energy_age a WHERE a.tenant_id = f_tenant_id AND a.selected_date = f_selected_date)
	THEN
		-- Do full calculation with recursive CTE
		-- This is expensive but accurate
		WITH RECURSIVE cte_energy_age AS (
			(
				SELECT
					1::int AS rn,
					e.tenant_id,
					e.hour,
					e.in_storage,
					e.en_stored,
					0::float AS ens
				FROM pv.energy e
				WHERE e.tenant_id = f_tenant_id
				AND e.hour < LEAST(pv.f_full_last_day(2) + INTERVAL '1' day, f_selected_date + INTERVAL '1439' minute)
				ORDER BY e.hour DESC
				LIMIT 1
			)
				--
				UNION ALL
				-- 
			(
				SELECT
					ea.rn+1 AS rn,
					ea.tenant_id,
					e.hour,
					ea.in_storage,
					(ea.en_stored + e.en_stored) AS en_stored,
					e.en_stored AS ens
				FROM cte_energy_age ea
				INNER JOIN pv.energy e ON e.tenant_id = ea.tenant_id
				WHERE ea.rn < v_max_recursion
				  AND e.hour < ea.hour 
				  AND e.en_stored > 0
				  AND (ea.en_stored + e.en_stored) <= ea.in_storage
				ORDER BY e.hour DESC
				LIMIT 1
			)
		)
		INSERT INTO pv.energy_age (selected_date, tenant_id, in_storage, ts_first_wh)
		SELECT
			f_selected_date AS selected_date,
			f_tenant_id AS tenant_id,
			f_last(e.en_stored) AS in_storage,
			MIN(e.hour) AS ts_first_wh
		FROM cte_energy_age e
		HAVING MIN(e.hour) IS NOT NULL
		ON CONFLICT DO NOTHING;
	END IF;

	RETURN query
		SELECT 
			a.selected_date, 
			a.tenant_id, 
			a.in_storage, 
			a.ts_first_wh 
		FROM pv.energy_age a 
		WHERE a.tenant_id = f_tenant_id 
		  AND a.selected_date = f_selected_date;

END
$BODY$
LANGUAGE plpgsql;
