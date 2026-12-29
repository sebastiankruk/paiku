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
CREATE OR REPLACE FUNCTION pv.f_energa_combined(f_tenant_id INT) 
RETURNS TABLE (hour timestamp, produced float4, consumed float4, rn int8) 
AS $$
	SELECT 
		DATE_TRUNC('HOUR', en.ts) AS hour,
		SUM(CASE WHEN en.producer THEN COALESCE(en.zone_1,0)+COALESCE(en.zone_2,0)+COALESCE(en.zone_3,0) ELSE 0 END) AS produced,
		SUM(CASE WHEN en.producer THEN 0 ELSE COALESCE(en.zone_1,0)+COALESCE(en.zone_2,0)+COALESCE(en.zone_3,0) END) AS consumed,
		row_number() OVER (ORDER BY DATE_TRUNC('HOUR', en.ts) ASC) AS rn
	FROM pv.energa en
	WHERE en.tenant_id = f_tenant_id
	GROUP BY 1
	ORDER BY 1 ASC
$$
LANGUAGE SQL;