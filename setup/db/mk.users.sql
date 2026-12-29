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
CREATE SCHEMA IF NOT EXISTS pv;
CREATE SCHEMA IF NOT EXISTS tenant;
CREATE SCHEMA IF NOT EXISTS bills;
CREATE SCHEMA IF NOT EXISTS costs;
CREATE SCHEMA IF NOT EXISTS service;
CREATE SCHEMA IF NOT EXISTS task;

DO $$
BEGIN
  CREATE USER ${PAIKU_DB_USER_LOGIN} PASSWORD '${PAIKU_DB_USER_PASSWORD}';
EXCEPTION WHEN others THEN
  ALTER ROLE ${PAIKU_DB_USER_LOGIN} WITH PASSWORD '${PAIKU_DB_USER_PASSWORD}';
  RAISE NOTICE 'paiku user already exists, only changing password';
END
$$;

