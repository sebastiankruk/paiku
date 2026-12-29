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
INSERT INTO pv.energa (ts, estimated, producer, zone_1, zone_2, zone_3, tariff_avg, tenant_id)
SELECT 
	ts,
	estimated,
	producer,
	pv.f_randomizeAVG(zone_1))   AS zone_1,
	pv.f_randomizeAVG(zone_2)) 	AS zone_2,
	pv.f_randomizeAVG(zone_3)) 	AS zone_3,
	AVG(tariff_avg) 			      AS tariff_avg,
	:tenant_id							    AS tenant_id
FROM pv.energa e
INNER JOIN tenant.profile p ON p.id = e.tenant_id AND NOT p.is_demo
WHERE ts > (SELECT GREATEST(CASE WHEN :initialize THEN NULL ELSE MAX(ts) END, '4/1/2022') FROM pv.energa WHERE tenant_id = :tenant_id )
GROUP BY 1, 2, 3
ORDER BY 1 ASC
LIMIT 10000
ON CONFLICT DO NOTHING;