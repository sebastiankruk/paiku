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
WITH del_energa AS (
  DELETE FROM pv.energa WHERE tenant_id = :tenant_id AND ts >= CAST(:day_next_after_last_full_day AS timestamp)
), del_solaredge AS (
  DELETE FROM pv.solaredge WHERE tenant_id = :tenant_id AND ts >= CAST(:day_next_after_last_full_day AS timestamp)
), del_energa_storage AS (
  DELETE FROM pv.energa_storage WHERE tenant_id = :tenant_id AND hour >= CAST(:day_next_after_last_full_day AS timestamp)
), del_energy AS (
  DELETE FROM pv.energy WHERE tenant_id = :tenant_id AND hour >= CAST(:day_next_after_last_full_day AS timestamp)
)
DELETE FROM pv.energy_age WHERE tenant_id = :tenant_id AND selected_date >= CAST(:day_next_after_last_full_day AS date);