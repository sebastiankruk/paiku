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
		WHEN errors IS NULL and initialize THEN 'initial'
		WHEN errors IS NULL and NOT initialize THEN 'update'
		WHEN errors LIKE 'SolarEdge:%' THEN 'failure-pv'
		WHEN errors LIKE 'Energa:%' THEN 'failure-energy'
		ELSE 'failure-other'
	END AS status_tag,
	start_at,
	finished_at,
	data_from,
	data_to,
	COALESCE(errors, '') AS errors
FROM task.sync
WHERE tenant_id = :tenant_id
  AND (NULLIF(:range_begin, '') IS NULL OR start_at    >= COALESCE(TO_TIMESTAMP(NULLIF(:range_begin, ''), 'YYYY-MM-DD'), TO_TIMESTAMP(0)))
  AND (NULLIF(:range_end,   '') IS NULL OR finished_at <= COALESCE(TO_TIMESTAMP(NULLIF(:range_end,   ''), 'YYYY-MM-DD'), CURRENT_TIMESTAMP))
ORDER BY start_at DESC
LIMIT 20
;