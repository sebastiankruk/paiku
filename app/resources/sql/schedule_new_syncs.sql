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
	WHERE active_since IS NOT NULL
	  AND active_until IS NULL
	  AND (
	  	e.id IS NOT NULL OR 
	  	s.id IS NOT NULL OR
	  	p.is_demo
	  )
)
, cte_recent_syncs AS (
	SELECT
		s.tenant_id,
		MAX(s.finished_at) FILTER (
			WHERE s.finished_at::date = CURRENT_TIMESTAMP::date
			  AND s.errors IS NULL
		) AS finished_at
	FROM task.sync s
	INNER JOIN tenant.profile p ON p.id = s.tenant_id AND NOT p.is_demo
	WHERE s.finished_at IS NULL
	   OR s.finished_at::date = CURRENT_TIMESTAMP::date
	   OR (
	   	 s.errors IS NOT NULL
	   	 AND s.finished_at > CURRENT_TIMESTAMP - INTERVAL '60 minutes'
	   )
	GROUP BY s.tenant_id
	HAVING COALESCE(BOOL_OR(s.finished_at IS NULL), FALSE)
	    OR COALESCE(BOOL_OR(s.finished_at::date = CURRENT_TIMESTAMP::date AND s.errors IS NULL), FALSE)
	    OR COALESCE(BOOL_OR(s.errors IS NOT NULL AND s.finished_at > CURRENT_TIMESTAMP - INTERVAL '60 minutes'), FALSE)
	    OR COUNT(*) FILTER (
	    	WHERE s.finished_at::date = CURRENT_TIMESTAMP::date
	    	  AND s.errors IS NOT NULL
	    ) >= 4
)
, cte_last_good_sync AS (
	SELECT MAX(finished_at) AS last_finished_at 
	FROM cte_recent_syncs
	LIMIT 1
)
, cte_recent_demo_syncs AS (
	SELECT 
		s.tenant_id,
		MAX(finished_at)
	FROM task.sync s
	INNER JOIN tenant.profile p ON p.id = s.tenant_id AND p.is_demo
	WHERE s.finished_at IS NULL 
	   OR ( 
	   	 s.finished_at > (SELECT last_finished_at FROM cte_last_good_sync) AND 
	     errors IS NULL
	   )
	GROUP BY 1
)
, cte_to_schedule AS (
	SELECT 
		s.id AS tenant_id, 
		s.is_demo,
		MAX(t.id) IS NULL AS initialize
	FROM cte_syncable s
	LEFT JOIN task.sync t ON t.tenant_id = s.id 
	WHERE s.id NOT IN (
		SELECT tenant_id FROM cte_recent_syncs
		UNION ALL
		SELECT tenant_id FROM cte_recent_demo_syncs
	)
	GROUP BY 1, 2
)
INSERT INTO task.sync (tenant_id, initialize) 
SELECT c.tenant_id, c.initialize 
FROM cte_to_schedule c
ORDER BY c.is_demo ASC, c.tenant_id ASC
RETURNING *
;