#!/usr/bin/env bash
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
#
# clone.sh — Clone a Paiku PostgreSQL database & env between local or remote hosts.
# Usage: scripts/clone.sh <src_loc> <src_name> <dst_loc> <dst_name> [src_host]
set -euo pipefail

SRC_LOC="${1:?src_loc required}"
SRC_NAME="${2:?src_name required}"
DST_LOC="${3:?dst_loc required}"
DST_NAME="${4:?dst_name required}"
SRC_HOST="${5:-}"
FORCE="${FORCE:-0}"

if [ "${DST_NAME}" = "prod" ] && [ "${FORCE}" != "1" ]; then
  echo "Refusing to overwrite prod destination without FORCE=1" >&2
  exit 1
fi

DUMP_FILE="$(mktemp /tmp/paiku-clone-XXXXXX.dump)"
trap 'rm -f "${DUMP_FILE}"' EXIT

if [ -n "${SRC_HOST}" ]; then
  echo "Dumping remote PostgreSQL from ${SRC_HOST}:${SRC_LOC} (${SRC_NAME})..."
  ssh "${SRC_HOST}" "cd '${SRC_LOC}' && docker compose exec -T postgres pg_dump -U \${POSTGRES_USER:-pvuser} -Fc \${POSTGRES_DB:-pvstats}" > "${DUMP_FILE}"
else
  echo "Dumping local PostgreSQL from ${SRC_LOC} (${SRC_NAME})..."
  if [ -f "${SRC_LOC}" ] && [[ "${SRC_LOC}" == *.dump ]]; then
    cp "${SRC_LOC}" "${DUMP_FILE}"
  else
    (cd "${SRC_LOC}" && docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-pvuser}" -Fc "${POSTGRES_DB:-pvstats}") > "${DUMP_FILE}"
  fi
fi

echo "Restoring into destination ${DST_LOC} (${DST_NAME})..."
COMPOSE_FILE="${DST_LOC}/docker-compose.prebuilt.yml"
[ -f "${COMPOSE_FILE}" ] || COMPOSE_FILE="${DST_LOC}/docker-compose.yml"
docker compose -f "${COMPOSE_FILE}" exec -T postgres \
  pg_restore -U "${POSTGRES_USER:-pvuser}" -d "${POSTGRES_DB:-pvstats}" --clean --if-exists --no-owner --no-privileges < "${DUMP_FILE}" || true

echo "OK: cloned ${SRC_NAME} -> ${DST_NAME}"
