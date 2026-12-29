#!/bin/bash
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
source .venv/bin/activate

# Exit codes: 1 cannot run, 2 a sync is already in progress. They were `exit -1` and
# `exit -2`, which are not negative in POSIX sh -- the shell takes them modulo 256, so
# `exit -1` is 255 and `exit -2` is 254, and nothing that reads them can tell what
# happened.
#
# The check used to be for `config.py`, the generated configuration module. That file no
# longer exists -- settings are in the committed paiku.toml and credentials in .env -- so
# the test failed on every invocation and this script could not run at all. It now checks
# for .env, which is the file that can be absent.
if [ ! -f .env ];
then
  echo "You need to create the .env file: cp .env.example .env";
  exit 1
fi

if [ -f .tenant.lock ];
then
  echo "Paiku sync in progress for tenant [$(cat .tenant.lock)]"
  exit 2
fi

TENANT_UUID=$1

echo "$TENANT_UUID" > .tenant.lock

# ---
# RUN sync
# ---
FLASK_APP=app flask data sync $TENANT_UUID $2 $3 $4 $5 $6 $7 $8 $9

rm .tenant.lock
