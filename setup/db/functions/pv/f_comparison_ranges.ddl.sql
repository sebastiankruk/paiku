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
DROP FUNCTION IF EXISTS pv.f_comparison_ranges(f_tenant_id INT, f_range_begin DATE, f_range_end DATE);
CREATE OR REPLACE FUNCTION pv.f_comparison_ranges(f_tenant_id INT, f_range_begin DATE, f_range_end DATE)
RETURNS TABLE (
   tenant_id INT,
 range_begin DATE,
   range_end DATE,
  range_diff INT
)
AS $$
WITH 
cte_current_period AS (
  SELECT
    v.tenant_id AS tenant_id,
    v.range_begin,
    v.range_end,
    v.range_diff
  FROM pv.f_valid_range(f_tenant_id, f_range_begin, f_range_end) v
)
, cte_previous_period AS (
  SELECT
    v.tenant_id AS tenant_id,
    v.range_begin,
    v.range_end,
    v.range_diff
  FROM cte_current_period p
  INNER JOIN pv.f_valid_range(p.tenant_id, 			                    -- f_tenant_id	
  						      (p.range_begin - p.range_diff)::DATE,     -- f_range_begin
  				              (p.range_begin)::DATE) v                  -- f_range_end
          ON v.range_end <= p.range_begin
)
, cte_year_back_period AS (
  SELECT
    v.tenant_id AS tenant_id,
    v.range_begin,
    v.range_end,
    v.range_diff
  FROM cte_current_period p
  INNER JOIN pv.f_valid_range(p.tenant_id, 			                    -- f_tenant_id	
  						      (p.range_begin - INTERVAL '1' year)::DATE,-- f_range_begin
  				              (p.range_end - INTERVAL '1' year)::DATE) v-- f_range_end
          ON v.range_end <= p.range_begin
)
SELECT * FROM cte_current_period
UNION ALL
SELECT * FROM cte_previous_period
UNION ALL
SELECT * FROM cte_year_back_period
$$
LANGUAGE SQL;