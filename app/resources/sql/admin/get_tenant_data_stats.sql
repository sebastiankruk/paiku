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
  WHERE u.tenant_id = :tenant_id
  ORDER BY u.id
)
SELECT 
  t.tenant_id                                           AS tenant_id,
  t.tenant_uuid                                         AS tenant_uuid, 
  f_first(t.user_login)                                 AS user_login,
  MAX(e.hour)::date                                     AS last_analyzed_day,
  pv.f_full_first_day(t.tenant_id)                      AS data_since,
  pv.f_full_last_day(t.tenant_id)                       AS data_until,
  t.is_demo                                             AS is_demo,
  t.active_since IS NULL OR t.active_until IS NOT NULL  AS is_disabled
FROM cte_tenant_users t
LEFT JOIN pv.energy e
    	ON e.tenant_id = t.tenant_id
GROUP BY 
  t.tenant_uuid, 
  t.tenant_id,
  t.active_since,
  t.active_until,
  t.is_demo
;
