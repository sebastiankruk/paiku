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
CREATE OR REPLACE FUNCTION pv.f_last_update_dates(f_tenant_id INT)
RETURNS TABLE (
	solaredge_update TIMESTAMP,
	energa_update    TIMESTAMP,
	good_update      TIMESTAMP,
	bad_update       TIMESTAMP
)
AS $$
WITH cte_last_solardge AS 
(
	SELECT max(ts) AS last_date
	FROM pv.solaredge 
	WHERE tenant_id = f_tenant_id
)
, cte_last_energa AS 
(
	SELECT max(ts) AS last_date
	FROM pv.energa 
	WHERE tenant_id = f_tenant_id
)
, cte_last_good_update AS 
(
	SELECT max(finished_at) AS last_date
	FROM task.sync 
	WHERE tenant_id = f_tenant_id
	AND errors IS NULL
)
, cte_last_bad_update AS
(
	SELECT max(finished_at) AS last_date
	FROM task.sync 
	WHERE tenant_id = f_tenant_id
	AND errors IS NOT NULL
	AND finished_at > (SELECT last_date FROM cte_last_good_update)
)
SELECT 
	s.last_date  AS solaredge_update,
	e.last_date  AS energa_update,
	gu.last_date AS good_update,
	bu.last_date AS bad_update
FROM 
	cte_last_solardge s, 
	cte_last_energa e, 
	cte_last_good_update gu, 
	cte_last_bad_update bu
$$
LANGUAGE SQL;