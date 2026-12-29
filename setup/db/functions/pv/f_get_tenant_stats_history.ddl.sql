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
DROP FUNCTION IF EXISTS pv.f_get_tenant_stats_history(f_tenant_id INT, f_range_begin TIMESTAMP, f_range_end TIMESTAMP);
CREATE OR REPLACE FUNCTION pv.f_get_tenant_stats_history(f_tenant_id INT, f_range_begin TIMESTAMP, f_range_end TIMESTAMP)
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
WITH 
cte_periods AS (
	SELECT tenant_id, range_begin, range_end
	FROM pv.f_all_ranges_back(f_tenant_id, f_range_begin::date, f_range_end::date) v
	ORDER BY v.rn ASC
)
SELECT s.*
FROM cte_periods p
INNER JOIN pv.f_get_tenant_stats(p.tenant_id, p.range_begin, p.range_end) s
        ON s.tenant_id = p.tenant_id
$$
LANGUAGE SQL;