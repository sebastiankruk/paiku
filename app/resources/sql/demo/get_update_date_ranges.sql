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
	MIN(min_ts) AS min_ts,
	MAX(max_ts) AS max_ts
FROM (
	SELECT 
		MIN(ts) AS min_ts, 
		MAX(ts) AS max_ts
	FROM pv.energa
	WHERE tenant_id = :tenant_id
	  AND ingest_ts = (SELECT max(ingest_ts) FROM pv.energa WHERE tenant_id = :tenant_id)
	UNION ALL
	SELECT
		MIN(ts) AS min_ts, 
		MAX(ts) AS max_ts
	FROM pv.solaredge
	WHERE tenant_id = :tenant_id
	  AND ingest_ts = (SELECT max(ingest_ts) FROM pv.solaredge WHERE tenant_id = :tenant_id)
) dt
;





