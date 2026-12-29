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
CREATE OR REPLACE FUNCTION f_month_diff(from_date DATE, to_date DATE)
RETURNS INT
AS $$
  SELECT (DATE_PART('year',  to_date) - DATE_PART('year',  from_date)) * 12 +
         (DATE_PART('month', to_date) - DATE_PART('month', from_date))$$
LANGUAGE SQL;;
