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
DROP FUNCTION IF EXISTS pv.f_get_tenant_stats(f_tenant_id INT, f_range_begin TIMESTAMP, f_range_end TIMESTAMP);
CREATE OR REPLACE FUNCTION pv.f_get_tenant_stats(f_tenant_id INT, f_range_begin TIMESTAMP, f_range_end TIMESTAMP)
RETURNS TABLE (
	tenant_id INTEGER,
  range_begin TIMESTAMP, 
  range_end TIMESTAMP,
	pv_produced FLOAT8,
	self_consumed FLOAT8,
	en_sent FLOAT8,
	en_stored FLOAT8,
	en_received FLOAT8,
	consumed FLOAT8,
	consumed_from_energa FLOAT8,
	virt_storage FLOAT8,
  day DATE
) 
AS $$
WITH cte_in_storage AS (
	SELECT 
		e.in_storage,
		e.hour::date AS day
	FROM pv.energy e
	WHERE e.tenant_id = f_tenant_id
	  AND pv.f_in_range(e.hour, f_range_begin, f_range_end)
	ORDER BY e.hour DESC
	LIMIT 1
)
, cte_consumed_from_energa AS (
	SELECT SUM(consumed_from_energa) AS consumed_from_energa
	FROM 
	(
		( 
			SELECT COALESCE(f_last(e.consumed_from_energa), 0) AS consumed_from_energa
			FROM pv.energy e
			WHERE e.tenant_id = f_tenant_id
			  AND e.hour < '4/1/2022'
    	  AND pv.f_in_range(e.hour, f_range_begin, f_range_end)
		)
		UNION ALL
		(
			SELECT COALESCE(SUM(e.consumed_from_energa), 0) AS consumed_from_energa
			FROM pv.energy e
			WHERE e.tenant_id = f_tenant_id
			  AND e.hour >= '4/1/2022'
    	  AND pv.f_in_range(e.hour, f_range_begin, f_range_end)
		)
	) AS last_consumed_from_energa
)
SELECT *
FROM 
(
  (
  SELECT 
    e.tenant_id,
    f_range_begin AS range_begin, 
    f_range_end AS range_end,
    SUM(e.pv_produced) AS pv_produced,
    SUM(e.self_consumed) AS self_consumed,
    SUM(e.en_sent) AS en_sent,
    SUM(e.en_stored) AS en_stored,
    SUM(e.en_received) AS en_received,
    SUM(e.consumed) AS consumed,
    ee.consumed_from_energa,
    s.in_storage AS virt_storage,
    s.day AS day
  FROM pv.energy e, 
      cte_in_storage s, 
      cte_consumed_from_energa ee
  WHERE e.tenant_id = f_tenant_id
    AND pv.f_in_range(e.hour, f_range_begin, f_range_end)
  GROUP BY e.tenant_id, f_range_begin, f_range_end, s.in_storage, s.day, ee.consumed_from_energa
  LIMIT 1
  )
  UNION ALL
  (
  SELECT 
    f_tenant_id AS tenant_id,
    f_range_begin AS range_begin, 
    f_range_end AS range_end,
    0.0 AS pv_produced,
    0.0 AS self_consumed,
    0.0 AS en_sent,
    0.0 AS en_stored,
    0.0 AS en_received,
    0.0 AS consumed,
    0.0 AS consumed_from_energa,
    0.0 AS virt_storage,
    CURRENT_DATE as day
  )
) AS results
LIMIT 1
$$
LANGUAGE SQL;