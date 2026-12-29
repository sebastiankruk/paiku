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
DROP FUNCTION IF EXISTS pv.f_valid_range(f_tenant_id INT, f_range_begin DATE, f_range_end DATE);
CREATE OR REPLACE FUNCTION pv.f_valid_range(f_tenant_id INT, f_range_begin DATE, f_range_end DATE)
RETURNS TABLE (
    tenant_id INT,
  range_begin DATE,
	range_end DATE,
   range_diff INT
)
AS $$
WITH
cte_end_value AS (
	SELECT 
		CASE 
			WHEN MIN(e.hour) < f_range_end AND f_range_end <= MAX(e.hour) AND f_range_begin < f_range_end THEN f_range_end 
			ELSE MAX(e.hour) 
		END::DATE AS range_end,
		MIN(e.hour) < f_range_end AND f_range_end <= MAX(e.hour) AND f_range_begin < f_range_end AS is_original_range_end,
		MIN(e.hour)::DATE AS min_range,
		MAX(e.hour)::DATE AS max_range
	FROM pv.energy e 
	WHERE e.tenant_id = f_tenant_id
)
, cte_begin_value AS (
	SELECT
	  f_tenant_id AS tenant_id,
		CASE 
			WHEN v.is_original_range_end AND (v.min_range <= f_range_begin AND f_range_begin < v.max_range) THEN f_range_begin
			WHEN v.range_end - ABS(f_range_end - f_range_begin) > v.min_range THEN v.range_end - ABS(f_range_end - f_range_begin)
			ELSE v.min_range
		END::DATE AS range_begin,
		range_end
	FROM cte_end_value v
)
SELECT
	v.tenant_id,
	v.range_begin,
	v.range_end,
	(v.range_end - v.range_begin) AS range_diff
FROM cte_begin_value v
$$
LANGUAGE SQL;