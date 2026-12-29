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
CREATE OR REPLACE VIEW pv.v_solaredge_dates AS
	SELECT 
		se.ts::date AS day,
		tenant_id
	FROM pv.solaredge se
	WHERE se.value >= 0
	GROUP BY 1, 2
	HAVING COUNT(se.ts) > 4*6
	ORDER BY 1 ASC;
