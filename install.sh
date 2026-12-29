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
# Install paiku's system dependencies, then its environment, then its database.
#
# Configuration is not created here any more. There were two steps for it --
# `setup/make-params.sh` and `setup/make-paiku-config.sh` -- which prompted for
# credentials and wrote `configuration/params.py` and `config.py`. Both are deleted in
# 0.13.0, and `.env` is written by hand, because a script that prompts for six
# credentials produces a configuration file that differs on every machine and cannot be
# reproduced from a checkout.
#
# So this script now *requires* a `.env` and says where it comes from, instead of
# generating one. `deployment-configuration` §8 repairs the rest of this flow -- it
# printed the opposite of what each branch did and exited 1 unconditionally, so the
# environment and database steps were unreachable on a first run.
#
# Usage:
#   cp .env.example .env    # then fill it in
#   ./install.sh

set -eu

REPO_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
ENV_FILE="$REPO_ROOT/.env"

if [ ! -f "$ENV_FILE" ]; then
  printf '%s: %s not found.\n' "$0" "$ENV_FILE" >&2
  printf '\n' >&2
  printf '  Configuration is written by hand now. Copy the example and fill it in:\n\n' >&2
  printf '    cp .env.example .env\n\n' >&2
  printf '  Every non-credential setting is in paiku.toml, which is committed.\n' >&2
  printf "  .env holds the six credentials, each commented with what breaks without it.\n" >&2
  printf '\n' >&2
  printf '  The application refuses to start without PAIKU_SECRET_KEY,\n' >&2
  printf '  PAIKU_SECURITY_PASSWORD_SALT, PAIKU_DB_URL and PAIKU_POSTGRES_PASSWORD.\n' >&2
  exit 1
fi

printf 'Found .env\n'

# Checked here rather than only at application start, so a missing value is found by the
# person installing rather than by the first person to deploy. The application makes the
# same check and raises with the same list, which is why the two cannot disagree.
MISSING=""
for key in PAIKU_SECRET_KEY PAIKU_SECURITY_PASSWORD_SALT PAIKU_DB_URL PAIKU_POSTGRES_PASSWORD; do
  # Same parse as app/config.py and setup/grant-rights.sh: a quoted value is taken whole,
  # an unquoted one runs to end of line minus a ` #` comment.
  value="$(sed -n "s/^[[:space:]]*${key}[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" |
    head -n 1 |
    sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/" -e 's/[[:space:]]*#.*$//' |
    sed -e 's/[[:space:]]*$//')"
  if [ -z "$value" ] || [ "$value" = "CHANGE_ME" ]; then
    MISSING="$MISSING $key"
  fi
done

if [ -n "$MISSING" ]; then
  printf '%s: not set, or still the placeholder value:%s\n' "$0" "$MISSING" >&2
  printf '  See .env.example. The application will refuse to start with the same list.\n' >&2
  exit 1
fi

printf 'Credentials present\n\n'

. setup/install-paiku.sh

. setup/install-paiku-env.sh

. setup/init-paiku.sh
