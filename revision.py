#!/usr/bin/env python3
# encoding: utf-8
#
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
"""Resolve which commit the running application was built from.

The revision answers "which commit", which the version deliberately does not. The
footer used to render `VERSION.BUILD`, where BUILD was a millisecond timestamp
stamped on every commit, so two commits that changed nothing produced two different
displayed "versions" and the number answered no question anyone could act on. Here
the two are separate: the version says which release, the revision says which build
of it.

Resolution order:
    1. ``PAIKU_REVISION`` -- set by the deployment, the release build or a test.
    2. ``git rev-parse --short HEAD`` -- the checkout the application runs from.
    3. ``"unknown"`` -- no git and no environment. An honest answer beats a guess.

This is hand-written, unlike ``version.py``: it holds no version, so it has nothing
to generate and nothing to drift.
"""

import os
import subprocess

REVISION_ENV_VAR = "PAIKU_REVISION"
UNKNOWN = "unknown"
_TIMEOUT_SECONDS = 2

_resolved = None


def revision() -> str:
  """Return the revision of the running application, resolved once per process.

  Returns:
      str: The value of ``PAIKU_REVISION``, the short commit hash, or ``"unknown"``.
  """
  global _resolved  # pylint: disable=global-statement

  if _resolved is not None:
    return _resolved

  from_env = os.environ.get(REVISION_ENV_VAR, "").strip()
  if from_env:
    _resolved = from_env
    return _resolved

  try:
    result = subprocess.run(
      ["git", "rev-parse", "--short", "HEAD"],
      capture_output=True,
      check=True,
      timeout=_TIMEOUT_SECONDS,
    )
    _resolved = result.stdout.decode("utf-8", "replace").strip() or UNKNOWN
  except (subprocess.SubprocessError, OSError):
    # No git, no checkout, or git refusing to read a repository it does not own --
    # the last is what happens when uwsgi runs as another user than the checkout.
    _resolved = UNKNOWN

  return _resolved