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
"""Print one version's section from CHANGELOG.md, verbatim.

The release body is the changelog section, not a summary of it: a release entry
that says something different from the changelog is a second description to keep
in agreement, and the agreement is exactly what goes stale.

Usage:
    python scripts/changelog.py 0.10.0              # the section body, verbatim
    python scripts/changelog.py 0.10.0 --heading    # the heading line only
    python scripts/changelog.py 0.10.0 --check      # exit 1 if there is no section

Exits non-zero when the version has no section, naming it. A release with no
changelog entry ships undocumented changes, so this fails rather than warns.
"""

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = REPO_ROOT / "CHANGELOG.md"

# `## [0.10.0] - 2026-10-02`, `## [0.10.0] - UNRELEASED`, or a bare `## [0.10.0]`.
# The version is matched exactly -- `## [0.10.0]` must not match a `0.100.0` entry.
# The whole line is consumed, so the body starts after the heading's date.
HEADING = r"^## \[(?P<version>{version})\][^\n]*$"
VERSION_LIST_ITEM = r"^## \["

# The subheadings `python scripts/version.py` scaffolds. A section containing only
# these documents nothing while looking like it documents something, so it counts as
# empty: the whole point of refusing an empty section is defeated by an empty section
# with headings in it.
BOILERPLATE_HEADINGS = (
  "### Added",
  "### Changed",
  "### Deprecated",
  "### Removed",
  "### Fixed",
  "### Security",
)


def read_changelog() -> str:
  """Read CHANGELOG.md.

  Returns:
      str: The file's contents.

  Raises:
      SystemExit: If the file does not exist.
  """
  if not CHANGELOG.exists():
    print(f"FAIL: {CHANGELOG.relative_to(REPO_ROOT)} not found.", file=sys.stderr)
    sys.exit(1)
  return CHANGELOG.read_text(encoding="utf-8")


def section_for(text: str, version: str) -> tuple:
  """Find one version's heading and its body.

  Args:
      text (str): The changelog's contents.
      version (str): The version to find, without brackets.

  Returns:
      tuple: ``(heading line, body)``; the heading is None when absent.
  """
  match = re.search(HEADING.format(version=re.escape(version)), text, re.MULTILINE)
  if not match:
    return None, None

  rest = text[match.end() :]
  next_version = re.search(VERSION_LIST_ITEM, rest, re.MULTILINE)
  body = rest[: next_version.start()] if next_version else rest
  return match.group(0), body.strip("\n")


def is_empty_body(body: str) -> bool:
  """Say whether a section's body documents nothing.

  Args:
      body (str): The section body.

  Returns:
      bool: True when only the scaffolded subheadings and whitespace remain.
  """
  stripped = body
  for heading in BOILERPLATE_HEADINGS:
    stripped = stripped.replace(heading, "")
  return not stripped.strip()


def main() -> None:
  """Parse arguments and print what was asked for."""
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument("version", help="The version to read, e.g. 0.10.0")
  parser.add_argument(
    "--heading", action="store_true", help="Print the heading line instead of the body"
  )
  parser.add_argument(
    "--check",
    action="store_true",
    help="Print nothing; exit non-zero if the section is absent or empty",
  )
  args = parser.parse_args()

  text = read_changelog()
  heading, body = section_for(text, args.version)

  if heading is None:
    print(
      f"FAIL: CHANGELOG.md has no section for version [{args.version}].",
      f"Add one with: ## [{args.version}] - YYYY-MM-DD",
      "The release gate requires it, and an absent section is better than an empty one:",
      "an empty section looks documented and says nothing.",
      file=sys.stderr,
    )
    sys.exit(1)

  # The release body is this section, so a body that documents nothing would publish a
  # release entry that documents nothing.
  if is_empty_body(body):
    print(
      f"FAIL: the section for [{args.version}] in CHANGELOG.md is empty.",
      "A version with an empty section looks documented and says nothing.",
      "Write what changed and why, or do not release it.",
      file=sys.stderr,
    )
    sys.exit(1)

  if args.check:
    print(f"OK: CHANGELOG.md has a section for {args.version}: {heading}")
    return

  print(heading if args.heading else body)


if __name__ == "__main__":
  main()
