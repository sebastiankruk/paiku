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
WITH cte_dates_energa AS (
	SELECT 
		MIN(e.ts) AS energa_start,
		MAX(e.ts) AS energa_end
	FROM pv.energa e
	WHERE e.tenant_id = :tenant_id
)
, cte_dates_bill AS (
	SELECT 
		MAX(b.period_end) AS last_energa_bill
	FROM costs.energa_bills b
	WHERE b.tenant_id = :tenant_id
)
SELECT
	TO_CHAR(
		COALESCE(b.last_energa_bill + interval '1' day, 
						 e.energa_start,
						 CURRENT_DATE - interval '2' month), 
		'yyyy-mm-dd')	AS bill_start,
	TO_CHAR(
		LEAST(
			COALESCE(b.last_energa_bill + interval '1' day, 
							e.energa_start,
							CURRENT_DATE - interval '2' month) + interval '2' month,
			CURRENT_DATE), 
		'yyyy-mm-dd')	AS bill_end,
	e.energa_start,
	e.energa_end,
	b.last_energa_bill
FROM cte_dates_energa e,
		 cte_dates_bill b
;