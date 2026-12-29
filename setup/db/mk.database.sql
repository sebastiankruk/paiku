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
-- Create the database named in PAIKU_DB_URL, if it is not already there.
--
-- `\gexec` runs the string the SELECT produced as SQL, which is how "create it if it is
-- absent" is written without a second round trip: the SELECT yields no row when the
-- database exists, so no statement runs and there is nothing to fail.
--
-- Applied to the `postgres` maintenance database rather than to the database being
-- created, which does not exist yet.

SELECT 'CREATE DATABASE ${PAIKU_DB_NAME}'
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${PAIKU_DB_NAME}')\gexec