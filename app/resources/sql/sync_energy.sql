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
INSERT INTO pv.energy
  SELECT * FROM pv.f_energy(:tenant_id, :deposit_coef)
  WHERE "hour" > (SELECT COALESCE(MAX("hour"), '1/1/1970'::TIMESTAMP) FROM pv.energy WHERE tenant_id = :tenant_id)
  AND "hour" < (SELECT f_full_last_day::TIMESTAMP + INTERVAL '1 day' AS complete_day FROM pv.f_full_last_day(:tenant_id))
  ORDER BY "hour" ASC
