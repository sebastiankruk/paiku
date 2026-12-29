#!/usr/bin/env sh
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
if [ -f .paiku.initied ];
then
  echo "Skipping init-paiku.sh"
else
  echo "Running init-paiku.sh"

  # How to reach psql as a user who may create databases. A caller that already knows --
  # `LPSQL="docker exec -i paiku-db psql -U postgres"` when PostgreSQL is a container --
  # is taken at its word. It used to be overwritten unconditionally, which meant a
  # containerised database could never be initialised: the probe below only ever
  # produced a local `sudo -u postgres psql` or a local `psql`, and the one form that
  # reaches a container was discarded before any script could use it.
  if [ -z "${LPSQL:-}" ];
  then
    if sudo -u postgres psql -l >/dev/null 2>&1;
    then
      LPSQL="sudo -u postgres psql"
    else
      LPSQL="psql"
    fi
    export LPSQL
  fi

  # Every database name and role name comes from PAIKU_DB_URL in .env, read by
  # grant-rights.sh. It used to be written here as well, as the literal `pvstats` in an
  # `if`, a `grep` pattern and a `CREATE DATABASE`, so a deployment whose URL named a
  # different database created one database and then granted rights in another.
  ./setup/grant-rights.sh --create-database
  ./setup/grant-rights.sh "mk.users.sql"
  ./setup/grant-rights.sh "grant-rights.sql"

  ./paiku-cli.sh data initdb
  ./setup/grant-rights.sh "grant-rights.sql"

  ./setup/init-paiku-db-fv.sh

  touch .paiku.initied
fi