#!/usr/bin/env python3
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
"""Refuse a release whose version declarations do not agree with its branch.

The branch is the source of truth for what is about to ship, so a mismatch with
the packaging metadata is a release blocker rather than a warning.

Checks:
  1. every version declaration matches the version in the branch name
  2. CHANGELOG.md has a section for exactly that version

Usage:
    python scripts/validate_release.py             # derive the version from the branch
    python scripts/validate_release.py 0.11.0      # validate a specific version
    PAIKU_BRANCH=release/0.11.0 python scripts/validate_release.py

Every disagreement is reported together, not one per run: a gate that reports the
first problem turns a three-file mistake into three runs, and the second and third
runs are the ones somebody skips.
"""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PYPROJECT = REPO_ROOT / "pyproject.toml"
VERSION_PY = REPO_ROOT / "version.py"
PACKAGE_JSON = REPO_ROOT / "package.json"
CHANGELOG = REPO_ROOT / "CHANGELOG.md"

BRANCH_ENV_VAR = "PAIKU_BRANCH"
EXPECTED_BRANCH_FORM = "release/X.Y.Z or hotfix/X.Y.Z"
BRANCH_VERSION = re.compile(r"(?:release|hotfix)/(\d+\.\d+\.\d+)")
PY_DECLARATION = re.compile(r"""^\s*VERSION\s*=\s*["']([^"']+)["']""", re.MULTILINE)

# Sibling script, imported rather than copied: the gate and the release-notes slicer
# have to agree about what a changelog entry is, and two implementations of that
# question is how they stop agreeing. Running a script puts its own directory first on
# sys.path, so this resolves from `scripts/` whether invoked by path or as a module.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog  # noqa: E402  pylint: disable=wrong-import-position


def die(*messages: str) -> None:
  """Print each message to stderr and exit non-zero.

  Args:
      *messages (str): One line each, in the order they should be read.
  """
  for message in messages:
    print(f"FAIL: {message}", file=sys.stderr)
  sys.exit(1)


def current_branch() -> str:
  """Return the branch being validated.

  The branch is read from ``PAIKU_BRANCH`` when set, then from the environment's
  ``GITHUB_HEAD_REF``/``GITHUB_REF_NAME``, and only then from git. CI knows the
  branch as an expression; a local rehearsal knows it as a checked-out branch; and
  preferring the environment over git means a detached checkout -- which is what a
  pipeline's clone of a tag is -- cannot report a version for a branch that is not
  there.

  Returns:
      str: The branch name, or an empty string if it cannot be determined.
  """
  for variable in (BRANCH_ENV_VAR, "GITHUB_HEAD_REF", "GITHUB_REF_NAME"):
    value = os.environ.get(variable, "").strip()
    if value:
      return value

  try:
    result = subprocess.run(
      ["git", "-C", str(REPO_ROOT), "rev-parse", "--abbrev-ref", "HEAD"],
      capture_output=True,
      check=True,
      timeout=10,
    )
    branch = result.stdout.decode("utf-8").strip()
  except (subprocess.SubprocessError, OSError):
    return ""
  return "" if branch == "HEAD" else branch


def version_from_branch(branch: str) -> str:
  """Extract the release version from a branch name.

  Args:
      branch (str): The branch name.

  Returns:
      str: The version it releases.

  Raises:
      SystemExit: If no version can be extracted, stating the expected form.
  """
  match = BRANCH_VERSION.search(branch)
  if not match:
    die(
      f"Cannot extract a version from branch name '{branch}'.",
      f"Expected {EXPECTED_BRANCH_FORM}.",
      f"Set {BRANCH_ENV_VAR} or pass a version explicitly if this is not a release branch.",
    )
  return match.group(1)


def read_pyproject_version() -> str:
  """Read the canonical version from ``pyproject.toml``.

  Returns:
      str: The declared version, or an empty string.
  """
  try:
    with open(PYPROJECT, "rb") as fh:
      return str(tomllib.load(fh).get("project", {}).get("version", ""))
  except (FileNotFoundError, KeyError, tomllib.TOMLDecodeError):
    return ""


def read_version_py() -> str:
  """Read the version ``version.py`` declares.

  Returns:
      str: The declared version, or an empty string.
  """
  if not VERSION_PY.exists():
    return ""
  match = PY_DECLARATION.search(VERSION_PY.read_text(encoding="utf-8"))
  return match.group(1) if match else ""


def read_package_json_version() -> str:
  """Read the version ``package.json`` declares.

  Returns:
      str: The declared version, or an empty string.
  """
  if not PACKAGE_JSON.exists():
    return ""
  try:
    return str(json.loads(PACKAGE_JSON.read_text(encoding="utf-8")).get("version", ""))
  except json.JSONDecodeError:
    return ""


def check_changelog_entry(version: str, branch: str) -> list:
  """Require a changelog section for exactly *version*, dated, with a body in it.

  A release without a changelog entry ships undocumented changes, and a section that
  documents nothing is the same failure wearing a heading. The parsing and the
  emptiness rule come from `scripts/changelog.py` rather than being copied here, so the
  gate and the slicer cannot disagree about what counts as an entry.

  Args:
      version (str): The version being released.
      branch (str): The branch being validated, which decides whether the heading must be dated.

  Returns:
      list: An error for a missing, empty or undated section, otherwise empty.
  """
  relative = str(CHANGELOG.relative_to(REPO_ROOT))
  if not CHANGELOG.exists():
    return [f"{relative} not found; a release needs a changelog entry."]

  heading, body = changelog.section_for(CHANGELOG.read_text(encoding="utf-8"), version)
  if heading is None:
    return [
      f"{relative} has no section for version [{version}].",
      f"Add one with: ## [{version}] - YYYY-MM-DD",
    ]

  if changelog.is_empty_body(body):
    return [
      f"{relative} has an empty section for version [{version}].",
      "A version with an empty section looks documented and says nothing; write what changed.",
    ]

  # A release branch must carry a dated heading. This is here because 0.11.0 shipped with
  # `## [0.11.0] - UNRELEASED`: the "How to cut a release" procedure in docs/RELEASE_PROCESS.md
  # omitted `python scripts/version.py --date`, which the shorter recipe elsewhere in the same
  # document did include. A step that exists in one procedure and not the other is a step
  # somebody will miss, and a changelog whose newest entry says UNRELEASED forever is worse
  # than one with no entry -- it looks maintained.
  #
  # Only checked on a release branch. On main, `UNRELEASED` is correct: the version is a label
  # on work that has not shipped, which is what docs/ROADMAP.md's "Not yet released" records.
  on_release_branch = branch.startswith("release/") or branch.startswith("hotfix/")
  if on_release_branch and "UNRELEASED" in heading:
    return [
      f"{relative} still marks [{version}] as UNRELEASED, and this is a release branch.",
      "Run: python scripts/version.py --date",
      "The date is the release date, so it is stamped on the branch rather than by the",
      "workflow after the merge -- a tag whose changelog says UNRELEASED is a permanent",
      "record that the release was cut without being finished.",
    ]
  return []


def main() -> None:
  """Run every pre-release check, reporting all disagreements together."""
  args = [a for a in sys.argv[1:] if not a.startswith("-")]
  branch = current_branch()
  version = args[0] if args else version_from_branch(branch)

  errors = []

  declarations = (
    (PYPROJECT, read_pyproject_version),
    (VERSION_PY, read_version_py),
    (PACKAGE_JSON, read_package_json_version),
  )
  for path, reader in declarations:
    relative = str(path.relative_to(REPO_ROOT))
    if not path.exists():
      errors.append(f"{relative} is missing; a release needs a canonical version.")
      continue
    found = reader()
    if found != version:
      errors.append(f"{relative} has version '{found}', expected '{version}'.")

  errors.extend(check_changelog_entry(version, branch))

  if errors:
    die(
      f"Refusing to release {version}: {len(errors)} pre-release check(s) did not pass.",
      *errors,
    )

  print(
    f"OK: every version declaration agrees at {version}, and CHANGELOG.md has a dated, "
    f"non-empty section for it."
  )


if __name__ == "__main__":
  main()
