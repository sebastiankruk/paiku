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
CREATE OR REPLACE FUNCTION pv.f_full_last_day(f_tenant_id INT) RETURNS DATE
AS $$
	SELECT MIN(last_day)::date AS last_day FROM 
	(
		SELECT MAX(day) as last_day FROM pv.v_solaredge_dates WHERE tenant_id = f_tenant_id
		UNION 
		SELECT MAX(day) as last_day FROM pv.v_energa_dates WHERE tenant_id = f_tenant_id
	) 
	AS last_days
$$
LANGUAGE SQL;