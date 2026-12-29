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
cd /opt/paiku.eu/paiku/

# Exit code 2 means a sync is already running; it was `exit -2`, which POSIX sh turns
# into 254. Nothing reads it -- cron logs the output either way -- but a code that is not
# the one written is a code nobody can look up.

source .venv/bin/activate
PAIKU_LOG=`python paiku_log_path.py`

echo "$PAIKU_LOG"

if [ -f .tenant.lock ];
then
  echo "Paiku sync in progress for tenant [$(cat .tenant.lock)]"  >> $PAIKU_LOG
  exit 2
fi

echo "$TENANT_ID" > .tenant.lock

echo "`date '+%Y-%m-%d-%H:%M:%S'` DEBUG    cron     Starting to ingest measures for our tenant" >> $PAIKU_LOG

./paiku-cli.sh data schedule_syncs >> $PAIKU_LOG
./paiku-cli.sh data run_sync >> $PAIKU_LOG

rm .tenant.lock