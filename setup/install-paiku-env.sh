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
# Create the virtual environment and install requirements into it.
#
# Python 3.12. It was 3.9, and the gate that enforced it was broken in a way worth
# recording: it took the higher of `python3.9 --version` and a literal `3.10.0`, sorted
# them, and required the result to be exactly `3.10.0` -- so it passed only on 3.9 and
# refused 3.10, 3.11 and 3.12. 3.9 reached end of life in October 2025, so this refused
# every interpreter worth installing.
#
# It now requires 3.12 exactly, the version in `pyproject.toml`'s `requires-python`, and
# says what to install when it is absent.

set -eu

REQUIRED_PYTHON="3.12"

echo "Running install-paiku-env.sh"

found=""
for candidate in python3.12 python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    version="$("$candidate" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
    if [ "$version" = "$REQUIRED_PYTHON" ]; then
      found="$candidate"
      break
    fi
  fi
done

if [ -z "$found" ]; then
  printf 'Python %s is required and was not found.\n' "$REQUIRED_PYTHON" >&2
  printf '  On Ubuntu, python3.12 is not in the default archive on older releases:\n\n' >&2
  printf '    sudo add-apt-repository ppa:deadsnakes/ppa\n' >&2
  printf '    sudo apt update\n' >&2
  printf '    sudo apt install python3.12 python3.12-venv python3.12-dev\n\n' >&2
  printf "  On macOS: brew install python@3.12\n" >&2
  printf '\n  pyproject.toml declares requires-python = ">=%s"; this check and that\n' "$REQUIRED_PYTHON" >&2
  printf '  declaration are the same requirement stated twice, and both change together.\n' >&2
  exit 1
fi

printf 'Python %s found as %s\n' "$REQUIRED_PYTHON" "$found"

# The virtual environment was called `.env` until 0.11.0, which collided with the
# credential file of the same name: a directory and a file cannot share one name, so a
# server that had the old one could not be given a `.env` to read credentials from. If
# the old directory is there, it is renamed rather than recreated -- it holds the
# installed packages, and re-installing them is slower and produces a different set.
if [ -d .env ] && [ ! -f .env ]; then
  printf 'Renaming the virtual environment .env to .venv: .env is now the credential file.\n' >&2
  mv .env .venv
fi

if [ ! -d .venv ]; then
  if [ "$(uname -s)" = 'Darwin' ]; then
    OPENSSL_PREFIX="$(brew --prefix openssl)"
    export LDFLAGS="-L$OPENSSL_PREFIX/lib"
    export CFLAGS="-I$OPENSSL_PREFIX/include"
  fi

  # `python -m venv` rather than `virtualenv -p`: it uses the interpreter that was just
  # found, so the virtual environment cannot end up on a different version, and it needs
  # no second tool installed. `virtualenv` was a separate dependency for one feature the
  # standard library has.
  "$found" -m venv .venv
fi

# shellcheck disable=SC1091
. .venv/bin/activate

# uWSGI is installed from source and compiles against the interpreter in this venv, so the
# version reported here is the version it builds for.
printf 'Installing requirements into %s\n' "$(command -v python)"

pip3 install --upgrade pip
pip3 install -r requirements.txt