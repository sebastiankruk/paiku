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
WITH RECURSIVE periods AS (

  SELECT
    v.range_begin,     
    v.range_end,       
    v.range_diff,
    v.f_tenant_id AS tenant_id,
    1::int AS rn
  FROM pv.f_valid_range(1, 			    -- f_tenant_id	
  						'2023-03-10',   -- f_range_begin
  						'2023-03-17') v -- f_range_end
UNION ALL
  SELECT
    v.range_begin,     
    v.range_end,       
    v.range_diff,
    v.f_tenant_id AS tenant_id,
    p.rn + 1 AS rn
  FROM periods p
  INNER JOIN pv.f_valid_range(p.tenant_id, 			                        -- f_tenant_id	
  						                (p.range_begin - INTERVAL (p.range_diff+1) day)::DATE,   -- f_range_begin
  						                (p.range_begin - INTERVAL '1' day)::DATE) v -- f_range_end
          ON v.range_end < p.range_begin

)
SELECT *
FROM periods;





SELECT * FROM pv.f_get_tenant_stats(2, '2023-03-10', '2023-03-17');
