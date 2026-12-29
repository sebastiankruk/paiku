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
SELECT
	1000 * extract(epoch FROM pv.f_date_trunc(e.hour,
                                            CAST(:period_start AS varchar),
                                            CAST(:period_end AS varchar)))::BIGINT AS x,
       ROUND(SUM(e.pv_produced)::numeric, 2)::float                                 AS pv_produced,
       ROUND(SUM(e.en_sent)::numeric, 2)::float                                     AS en_sent,
   -1 * ROUND(SUM(e.self_consumed)::numeric, 2)::float                              AS self_consumed,
   -1 * ROUND(SUM(e.consumed)::numeric, 2)::float                                   AS consumed
FROM pv.energy e
WHERE e.tenant_id = :tenant_id
  AND e.hour >= CAST(:period_start AS timestamp)
  AND e.hour <  CAST(:period_end AS timestamp) + INTERVAL '1 second'
GROUP BY 1
ORDER BY 1 ASC
;
