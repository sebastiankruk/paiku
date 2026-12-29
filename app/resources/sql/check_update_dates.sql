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
	TO_CHAR(solaredge_update, 'yyyy-MM-dd HH24:MI') AS solaredge_update,
	TO_CHAR(energa_update,    'yyyy-MM-dd HH24:MI') AS energa_update,
	TO_CHAR(good_update,      'yyyy-MM-dd HH24:MI') AS good_update,
	TO_CHAR(bad_update, 	    'yyyy-MM-dd HH24:MI') AS bad_update
FROM 
	pv.f_last_update_dates(:tenant_id);