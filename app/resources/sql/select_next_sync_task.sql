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
WITH cte_next_sync AS (
  SELECT id, COALESCE(MAX(EXTRACT(EPOCH FROM start_at)), 0) AS start_ts
  FROM task.sync
  WHERE finished_at IS NULL
  GROUP BY 1
  ORDER BY 2 DESC, 1 ASC
  LIMIT 1
)
SELECT s.*
FROM task.sync s
INNER JOIN cte_next_sync c ON c.id = s.id
WHERE c.start_ts = 0
LIMIT 1