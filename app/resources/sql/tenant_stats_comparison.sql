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
WITH periods AS (
	SELECT
		tenant_id,
		range_begin,
		range_end
	FROM pv.f_comparison_ranges(:tenant_id, 
															NULLIF(:range_begin, '')::DATE, 
															NULLIF(:range_end, '')::DATE)
)
SELECT
	s.tenant_id,
	s.range_begin,
	s.range_end,
	s.pv_produced,
	s.self_consumed,
	s.en_sent,
	s.en_stored,
	s.en_received,
	s.consumed,
	s.consumed_from_energa,
	s.virt_storage,
	s.day
FROM periods p
INNER JOIN pv.f_get_tenant_stats(p.tenant_id, p.range_begin, p.range_end) s 
        ON s.tenant_id = p.tenant_id
;