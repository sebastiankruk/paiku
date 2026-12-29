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
DROP FUNCTION IF EXISTS pv.f_in_range(ts TIMESTAMP, range_begin VARCHAR, range_end VARCHAR);
CREATE OR REPLACE FUNCTION pv.f_in_range(ts TIMESTAMP, range_begin VARCHAR, range_end VARCHAR)
RETURNS BOOL
AS $$
SELECT range_begin = '' 
    OR range_end = '' 
    OR ( ts::date >= range_begin::TIMESTAMP 
     AND ts::date <= range_end::TIMESTAMP);
$$
LANGUAGE SQL;

DROP FUNCTION IF EXISTS pv.f_in_range(ts TIMESTAMP, range_begin TIMESTAMP, range_end TIMESTAMP);
CREATE OR REPLACE FUNCTION pv.f_in_range(ts TIMESTAMP, range_begin TIMESTAMP, range_end TIMESTAMP)
RETURNS BOOL
AS $$
SELECT range_begin IS NULL 
    OR range_end IS NULL 
    OR ( ts::date >= range_begin 
     AND ts::date <= range_end);
$$
LANGUAGE SQL;