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
-- Create a function that always returns the first non-NULL value:
CREATE OR REPLACE FUNCTION public.f_first_agg (anyelement, anyelement)
  RETURNS anyelement
  LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS
'SELECT $1';
-- Then wrap an aggregate around it:
CREATE OR REPLACE AGGREGATE public.f_first (anyelement) (
  SFUNC    = public.f_first_agg
, STYPE    = anyelement
, PARALLEL = safe
);
-- Create a function that always returns the last non-NULL value:
CREATE OR REPLACE FUNCTION public.f_last_agg (anyelement, anyelement)
  RETURNS anyelement
  LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS
'SELECT $2';
-- Then wrap an aggregate around it:
CREATE OR REPLACE AGGREGATE public.f_last (anyelement) (
  SFUNC    = public.f_last_agg
, STYPE    = anyelement
, PARALLEL = safe
);-- Create a function that always returns the last non-NULL value: