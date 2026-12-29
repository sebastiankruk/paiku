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
WITH cte_syncable AS (
	SELECT 
		p.id, 
		p.tenant_uuid, 
		p.is_demo
	FROM tenant.profile p
	LEFT JOIN service.energa e ON e.tenant_id = p.id
	LEFT JOIN service.solaredge s ON s.tenant_id = p.id
	WHERE p.tenant_uuid = :tenant_uuid
		AND active_since IS NOT NULL
	  AND active_until IS NULL
	  AND (
	  	e.id IS NOT NULL OR 
	  	s.id IS NOT NULL OR
	  	p.is_demo
	  )
)
, cte_recent_syncs AS (
	SELECT DISTINCT s.tenant_id
	FROM task.sync s
	INNER JOIN tenant.profile p ON p.id = s.tenant_id
	WHERE finished_at IS NULL 
	   OR ( 
	   	 s.finished_at::date = CURRENT_TIMESTAMP::date AND 
	     errors IS NULL AND
	     p.is_demo
	   )
)
, cte_to_schedule AS (
  SELECT 
    s.id AS tenant_id, 
		s.is_demo,
    MAX(t.id) IS NULL AS initialize
  FROM cte_syncable s
  LEFT JOIN task.sync t ON t.tenant_id = s.id 
  WHERE s.id NOT IN (SELECT tenant_id FROM cte_recent_syncs)
  GROUP BY 1, 2
)
INSERT INTO task.sync (tenant_id, initialize) 
SELECT c.tenant_id, c.initialize 
FROM cte_to_schedule c
RETURNING id
;