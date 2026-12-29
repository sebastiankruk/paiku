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
WITH cte_tenant_users AS (
  SELECT 
    p.tenant_uuid  AS tenant_uuid, 
    p.id           AS tenant_id, 
    u.id           AS user_id, 
    u.login        AS user_login,
    p.active_since AS active_since,
    p.active_until AS active_until,
    p.is_demo      AS is_demo
  FROM tenant.user u
  INNER JOIN tenant.profile p ON p.id = u.tenant_id
  ORDER BY u.id
)
SELECT 
  t.tenant_id                                                                     AS tenant_id,
  t.tenant_uuid                                                                   AS tenant_uuid, 
  f_first(t.user_login)                                                           AS tenant_first_login,
	TO_CHAR(l.solaredge_update, 'yyyy-MM-dd HH24:MI')                               AS solaredge_update,
	TO_CHAR(l.energa_update,    'yyyy-MM-dd HH24:MI')                               AS energa_update,
	TO_CHAR(l.good_update,      'yyyy-MM-dd HH24:MI')                               AS good_update,
	TO_CHAR(l.bad_update, 	    'yyyy-MM-dd HH24:MI')                               AS bad_update,
  CASE
    WHEN t.active_since IS NULL OR t.active_until IS NOT NULL THEN 'disabled'
    WHEN l.bad_update IS NOT NULL                             THEN 'error'
    WHEN COALESCE(
         EXTRACT(DAY FROM now()::date-l.good_update) + 
         EXTRACT(DAY FROM now()::date-l.solaredge_update) + 
         EXTRACT(DAY FROM now()::date-l.energa_update),
       10000) > 3                                             THEN 'delayed'
                                  ELSE 'ok'
  END                                                                             AS status,
  t.is_demo                                                                       AS is_demo,
  t.active_since IS NULL OR t.active_until IS NOT NULL                            AS is_disabled 
FROM cte_tenant_users t
INNER JOIN pv.f_last_update_dates(tenant_id) l ON TRUE
GROUP BY 
  t.tenant_uuid, 
  t.tenant_id,
  t.active_since,
  t.active_until,
  t.is_demo,
  l.solaredge_update,
  l.energa_update,
  l.good_update,
  l.bad_update
;

