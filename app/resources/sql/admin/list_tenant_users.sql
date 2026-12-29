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
	CASE 
		WHEN is_admin     and password_hash IS NOT NULL THEN 'admin'
		WHEN NOT is_admin and password_hash IS NOT NULL THEN 'normal'
		ELSE 'inactive'
	END                       AS status_tag,
	login,
	COALESCE(email, '')       AS email,
	create_ts,
	update_ts,
	is_admin,
	password_hash IS NOT NULL AND NOT is_disabled AS is_active
FROM tenant.user 
WHERE tenant_id = :tenant_id
;