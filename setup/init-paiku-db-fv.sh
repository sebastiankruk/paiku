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
# Apply every fv_*.sql fixture, then re-apply the grants so the fixtures are covered too.

# Each file goes through grant-rights.sh rather than through `eval "lpsql -d pvstats -f
# $f"`, so the database it connects to is the one in PAIKU_DB_URL instead of the literal
# `pvstats` that was written here, the connection is LPSQL the caller supplied, and the
# file name never becomes part of a command string.
for fixture in setup/db/fv_*.sql; do
  if [ -f "$fixture" ]; then
    echo "Creating $(basename "$fixture")"
    ./setup/grant-rights.sh "$(basename "$fixture")"
  fi
done

./setup/grant-rights.sh "grant-rights.sql"