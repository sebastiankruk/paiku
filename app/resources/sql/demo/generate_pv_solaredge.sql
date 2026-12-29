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
INSERT INTO pv.solaredge
(ts, value, tenant_id)
SELECT 
	ts,
	pv.f_randomizeAVG(value)) AS value,
	:tenant_id               AS tenant_id
FROM pv.solaredge e
INNER JOIN tenant.profile p ON p.id = e.tenant_id AND NOT p.is_demo
WHERE ts > (SELECT GREATEST(CASE WHEN :initialize THEN NULL ELSE MAX(ts) END, '4/1/2022') FROM pv.solaredge WHERE tenant_id = :tenant_id )
GROUP BY 1
ORDER BY 1 ASC
LIMIT 10000
ON CONFLICT DO NOTHING;
