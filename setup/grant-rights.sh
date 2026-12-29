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
# Apply a database script from setup/db/, with the role's name and password taken
# from .env.
#
#   ./setup/grant-rights.sh mk.users.sql      create or update the role and schemas
#   ./setup/grant-rights.sh grant-rights.sql  re-apply the grants
#   ./setup/grant-rights.sh --create-database  create the database named in PAIKU_DB_URL
#   ./setup/grant-rights.sh --print-sql mk.users.sql   show the SQL, apply nothing
#
# What this replaced, and why each part:
#
#   . configuration/params.py | envsubst
#     `params.py` was a Python file that happened to hold `NAME=value` lines, which
#     is also valid shell -- so it was sourced. That made a credential file readable
#     as shell, meant `setup/make-params.sh` could never emit anything else, and meant
#     `envsubst` (gettext-base) had to be installed. Both are gone: the value comes
#     from `.env`, parsed below, and the substitution is done by awk.
#
#   chmod 444 $TMPF
#     The templated script contains the role's password, and 444 is world-readable.
#     No file is written at all now: the SQL goes to psql on stdin. `--print-sql` sends
#     it to stdout instead, which is a terminal or a pipe the caller already chose.
#
#     An earlier version of this kept a `--keep-sql` file and removed it with a trap. It
#     leaked, twice over. A POSIX shell defers trap handling while a foreground child
#     runs, so an interrupt during `psql` does not reach the trap until psql returns --
#     verified on SIGINT and on SIGTERM. Moving the trap out of the subshell did not
#     help, because the deferral is not about which shell installed it. A password on
#     disk that disappears only when nothing goes wrong is not removed on the occasions
#     it matters, so the file is gone rather than its cleanup made more careful.
#
#   export PAIKU_DB_USER_LOGIN=
#     Set to empty immediately before sourcing a file that overwrote it. Removed.
#
#   alias lpsql="$LPSQL" + eval
#     `alias` is not expanded in a non-interactive shell, so this worked only because of
#     the `eval`. Replaced by splitting LPSQL into words -- see run_psql.
#
# Substituting safely: the password goes to awk through the environment, and awk reads
# it with ENVIRON, which is a literal lookup. A password containing `$(...)`, a
# backtick, a quote or a newline is substituted as text and is never interpreted --
# which is the whole reason this is not `sed` with the value spliced into the script.

set -eu

REPO_ROOT="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
ENV_FILE="${PAIKU_ENV_FILE:-$REPO_ROOT/.env}"
DB_SCRIPT_DIR="$REPO_ROOT/setup/db"
LPSQL="${LPSQL:-psql}"

PRINT_SQL=0
CREATE_DATABASE=0
SQL_SCRIPT=""

for argument in "$@"; do
  case "$argument" in
    --print-sql) PRINT_SQL=1 ;;
    --create-database) CREATE_DATABASE=1 ;;
    -*) printf '%s: unknown option %s\n' "$0" "$argument" >&2; exit 2 ;;
    *) SQL_SCRIPT="$argument" ;;
  esac
done

if [ -z "$SQL_SCRIPT" ] && [ "$CREATE_DATABASE" -eq 0 ]; then
  printf 'usage: %s [--print-sql] [--create-database] <script.sql>\n' "$0" >&2
  printf '  scripts in %s:\n' "$DB_SCRIPT_DIR" >&2
  for available in "$DB_SCRIPT_DIR"/*.sql; do
    printf '    %s\n' "$(basename "$available")" >&2
  done
  exit 2
fi

# --- read .env ------------------------------------------------------------
# A parser, not a `source`. Sourcing executes the file, so a password containing
# `$(...)` or a backtick would run as a command. The format is KEY=value with `#`
# comments -- the same format app/config.py reads, which is why the two agree.
read_env_value() {
  # Print the value of one key from .env, if set and non-empty.
  #
  #   $1  the key
  #
  # Returns 1 if the key is absent or empty, so the caller can require it.
  _key="$1"
  [ -f "$ENV_FILE" ] || return 1
  # A quoted value is taken whole, minus the quotes: a `#` inside it is part of the
  # value, because a generated password contains them.
  sed -n "s/^[[:space:]]*\($_key\)[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" |
    head -n 1 |
    sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/" -e 's/[[:space:]]*#.*$//' |
    sed -e 's/[[:space:]]*$//' |
    grep -v '^$'
}

DB_URL="$(read_env_value PAIKU_DB_URL || true)"
DB_PASSWORD="$(read_env_value PAIKU_POSTGRES_PASSWORD || true)"

if [ -z "$DB_URL" ]; then
  printf '%s: PAIKU_DB_URL is not set in %s\n' "$0" "$ENV_FILE" >&2
  printf '  It is the only declaration of the connection, and the role is created for it.\n' >&2
  printf '  See .env.example.\n' >&2
  exit 1
fi
if [ -z "$DB_PASSWORD" ]; then
  printf '%s: PAIKU_POSTGRES_PASSWORD is not set in %s\n' "$0" "$ENV_FILE" >&2
  printf '  This script applies the role'"'"'s password; the application reads the same value\n' >&2
  printf '  from inside PAIKU_DB_URL, and the two must match. See .env.example.\n' >&2
  exit 1
fi

# --- require the password to be usable in a URL ------------------------------
# Checked before the URL is parsed, because a password containing `@` or `/` changes
# what the URL's authority section contains: parse first, and the script reads the
# password as the host and reports a missing database name -- a true observation
# about the wrong thing.
#
# The password is required to be URL-safe, and refused if it is not.
#
# PAIKU_DB_URL and PAIKU_POSTGRES_PASSWORD are one credential written twice, and this
# script checks that they agree. That check cannot be satisfied by a password
# containing a character the URL must encode: percent-encoding it in the URL makes the
# two differ, and leaving it raw breaks the URL's own parsing. So rather than decode one
# side to make them match, the password is required not to need encoding -- which is
# also why .env.example recommends `openssl rand -hex 24`, whose output is hex.
#
# `%` is refused as well as the characters that would have to be encoded, because an
# already-encoded password would be indistinguishable from a literal `%`.
case "$DB_PASSWORD" in
  *%*|*@*|*/**|*#*|*:*|*\?*|*" "*)
    printf '%s: PAIKU_POSTGRES_PASSWORD cannot appear in PAIKU_DB_URL unchanged.\n' "$0" >&2
    printf '  It contains a character a URL must encode (%% @ / # : ? or a space), and the\n' >&2
    printf '  two places this credential is written have to agree exactly.\n' >&2
    printf '  Generate a URL-safe one: openssl rand -hex 24\n' >&2
    exit 1
    ;;
esac

# Quoted into the SQL by setup/db/mk.users.sql, which writes
# `PASSWORD '${PAIKU_DB_USER_PASSWORD}'`. A quote inside the value closes that literal
# early, and PostgreSQL then reports the character that follows -- which is usually not
# the quote:
#
#   ERROR:  unterminated quoted identifier at or near ""y!+_=-{}[]^,.<>~*'q';
#                                                              ^
#
# The caret sits on the double quote, not on the apostrophe that caused it. The DO
# block's ALTER ROLE never runs, so the role keeps its previous password while
# PAIKU_DB_URL carries the new one, and the application fails to authenticate -- which is
# the same failure this script exists to prevent, arriving from the other direction.
case "$DB_PASSWORD" in
  *\'*|*\"*)
    printf '%s: PAIKU_POSTGRES_PASSWORD cannot appear in the SQL without quoting.\n' "$0" >&2
    printf '  It contains a quote. mk.users.sql writes it inside single quotes, and a\n' >&2
    printf '  quote closes that literal early, so PostgreSQL reports the character after\n' >&2
    printf '  it rather than the quote. The role then keeps its previous password and the\n' >&2
    printf '  application cannot authenticate with the one in PAIKU_DB_URL.\n' >&2
    printf '  Generate a URL-safe and quotable one: openssl rand -hex 24\n' >&2
    exit 1
    ;;
esac

# --- take the role from the URL, and require the two passwords to agree ----
# postgresql://user:password@host:port/dbname
#
# The user and database are parsed out of the URL rather than asked for again, so a
# deployment cannot grant to one role and connect as another. The password is
# compared, because a mismatch produces an authentication error that reads as a
# PostgreSQL fault and is not one.
case "$DB_URL" in
  *://*) ;;
  *) printf '%s: PAIKU_DB_URL is not a URL: %s\n' "$0" "$DB_URL" >&2; exit 1 ;;
esac

_remainder="${DB_URL#*://}"
_authority="${_remainder%%@*}"
_hostpart="${_remainder#*@}"
if [ "$_remainder" = "$_hostpart" ]; then
  printf '%s: PAIKU_DB_URL has no "@", so it names no user: %s\n' "$0" "$DB_URL" >&2
  exit 1
fi
DB_USER="${_authority%%:*}"
URL_PASSWORD=""
case "$_authority" in
  *:*) URL_PASSWORD="${_authority#*:}" ;;
  *) printf '%s: PAIKU_DB_URL has no password: %s\n' "$0" "$DB_URL" >&2
     printf '  The role is created with a password, so the URL must carry one.\n' >&2
     exit 1 ;;
esac
DB_NAME="${_hostpart##*/}"
DB_NAME="${DB_NAME%%\?*}"
case "$_hostpart" in
  */*) ;;
  *) printf '%s: PAIKU_DB_URL has no database name: %s\n' "$0" "$DB_URL" >&2; exit 1 ;;
esac

if [ -z "$DB_USER" ]; then
  printf '%s: PAIKU_DB_URL has no user name: %s\n' "$0" "$DB_URL" >&2
  exit 1
fi

# The database name goes into SQL unquoted -- `CREATE DATABASE <name>` and
# `GRANT ... ON DATABASE <name>` -- so unlike the password, which is refused only for
# characters that break the URL or the literal it sits in, the name has to be an
# identifier PostgreSQL accepts bare. Anything else is refused here rather than
# templated into a statement that fails somewhere further along, naming a line of a
# generated script rather than the value in .env.
case "$DB_NAME" in
  ''|*[!A-Za-z0-9_$-]*)
    printf '%s: the database name in PAIKU_DB_URL is not usable in SQL: %s\n' "$0" "$DB_NAME" >&2
    printf '  It is applied unquoted, so it must be letters, digits, underscore or dollar.\n' >&2
    printf '  A name needing quotes belongs in a different kind of database.\n' >&2
    exit 1
    ;;
esac

if [ "$URL_PASSWORD" != "$DB_PASSWORD" ]; then
  printf '%s: PAIKU_POSTGRES_PASSWORD does not match the password inside PAIKU_DB_URL.\n' "$0" >&2
  printf '  They are one credential written in two places on purpose, and this script\n' >&2
  printf '  applies the one while the application connects with the other.\n' >&2
  exit 1
fi

# --- choose what to apply, and where ---------------------------------------
# `postgres` is PostgreSQL's own maintenance database, guaranteed to exist since 9.3,
# and is the one connection available before the database being created exists. It is a
# property of the server, not of this deployment, so unlike the database name it is not
# read from .env.
MAINTENANCE_DB="postgres"

if [ "$CREATE_DATABASE" -eq 1 ]; then
  SQL_SCRIPT="mk.database.sql"
  TARGET_DB="$MAINTENANCE_DB"
  printf 'Ensuring the database %s exists\n' "$DB_NAME"
else
  TARGET_DB="$DB_NAME"
fi

if [ ! -f "$DB_SCRIPT_DIR/$SQL_SCRIPT" ]; then
  printf '%s: no such script: %s\n' "$0" "$DB_SCRIPT_DIR/$SQL_SCRIPT" >&2
  exit 1
fi

# --- substitute and apply ---------------------------------------------------
export PAIKU_DB_USER_LOGIN="$DB_USER"
export PAIKU_DB_USER_PASSWORD="$DB_PASSWORD"
export PAIKU_DB_NAME="$DB_NAME"

# awk reads the values from the environment rather than being given them with -v,
# because -v processes backslash escapes in its argument and ENVIRON does not. That
# is what makes a password with a backslash in it come out unchanged.
substitute() {
  awk '
    {
      line = $0
      while (match(line, /\$\{[A-Z_]+\}/)) {
        token = substr(line, RSTART + 2, RLENGTH - 3)
        if (token in ENVIRON) {
          line = substr(line, 1, RSTART - 1) ENVIRON[token] substr(line, RSTART + RLENGTH)
        } else {
          line = substr(line, 1, RSTART - 1) "<<" token ">>" substr(line, RSTART + RLENGTH)
        }
      }
      print line
    }
  '
}

# A leftover ${...} would reach PostgreSQL as a syntax error, which is a confusing way
# to learn a placeholder is misspelled -- so they are named before the script is sent.
UNRESOLVED="$(substitute < "$DB_SCRIPT_DIR/$SQL_SCRIPT" | grep -o '<<[A-Z_]*>>' | sort -u || true)"
if [ -n "$UNRESOLVED" ]; then
  printf '%s: %s has placeholders this script does not supply:\n' "$0" "$SQL_SCRIPT" >&2
  for name in $UNRESOLVED; do
    printf '  %s\n' "$name" >&2
  done
  exit 1
fi

if [ "$PRINT_SQL" -eq 1 ]; then
  # To stdout, not a file: the caller asked to read it, and stdout is wherever they were
  # already looking. A file would put the password somewhere it could be forgotten.
  substitute < "$DB_SCRIPT_DIR/$SQL_SCRIPT"
  printf '# Not applied: --print-sql. Re-run without it to apply %s.\n' "$SQL_SCRIPT" >&2
  exit 0
fi

printf 'Applying %s as role %s to database %s\n' "$SQL_SCRIPT" "$DB_USER" "$TARGET_DB"

# LPSQL may be several words -- `sudo -u postgres psql`, or `docker exec -i NAME psql` --
# so it is expanded unquoted into words and run through `sh -c` with the SQL on stdin.
# The old `eval "lpsql -d pvstats -a -f $TMPF"` did the same job by building a command
# string; this does it without the string, so a path with a space in it cannot turn into
# two arguments.
#
# `sh -c` rather than eval: the command is LPSQL as given, and the SQL arrives on stdin
# rather than being interpolated into it. Nothing from .env is ever part of a command.
run_psql() {
  # shellcheck disable=SC2086  # LPSQL is deliberately split into words.
  sh -c "$LPSQL --dbname=\"$TARGET_DB\" --file=-"
}

# The SQL goes to psql on stdin, so the password is never written anywhere at any point in
# this script's life. Nothing to clean up, and nothing a signal can leave behind.
substitute < "$DB_SCRIPT_DIR/$SQL_SCRIPT" | run_psql

printf 'Done: %s\n' "$SQL_SCRIPT"
