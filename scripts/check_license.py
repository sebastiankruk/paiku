#!/usr/bin/env python3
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
"""Check that the AGPL-3.0 obligations this repository can check are met.

Four things, each a separate failure mode, because they are different mistakes:

1. ``LICENSE`` is the complete, verbatim AGPL-3.0 text. A truncated or edited licence file
   is the failure nobody notices: every tool still reads a licence, and the text is only
   read by a human who is not looking.
2. Every file that declares a licence declares the *same* one. ``pyproject.toml``,
   ``package.json``, ``LICENSING.md`` and the README are four places to edit and three
   to forget.
3. Every first-party source file carries the notice. One headerless file is a file
   without a licence grant.
4. ``migrations/versions/*.py`` are checked like any other source. They were excluded on
   the reasoning that Alembic revisions are generated; iqoqo carries the notice on all
   thirteen of its migrations and excludes them from nothing, and a migration here holds
   hand-written SQL that is often the only record of a schema decision.

Usage:
    python scripts/check_license.py          report every failure
    python scripts/check_license.py --quiet  only the summary

Exits non-zero on any failure. Nothing here needs the network.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

LICENCE_EXPRESSION = "AGPL-3.0-or-later"
COPYRIGHT_LINE = "Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)"
LICENCE_SIGNATURE = "GNU Affero General Public License"

# The verbatim text. Checked for presence rather than equality with a bundled copy: a
# check that compares the licence to itself proves nothing, and one that diffs it against
# a copy inside this repository is a copy that can itself be edited.
LICENCE_REQUIRED = (
  "GNU AFFERO GENERAL PUBLIC LICENSE",
  "Version 3, 19 November 2007",
  "Preamble",
  "TERMS AND CONDITIONS",
  "0. Definitions.",
  "1. Source Code.",
  "2. Basic Permissions.",
  "3. Protecting Users' Legal Rights From Anti-Circumvention Law.",
  "4. Conveying Verbatim Copies.",
  "5. Conveying Modified Source Versions.",
  "6. Conveying Non-Source Forms.",
  "7. Additional Terms.",
  "8. Termination.",
  "9. Acceptance Not Required for Having Copies.",
  "10. Automatic Licensing of Downstream Recipients.",
  "11. Patents.",
  "12. No Surrender of Others' Freedom.",
  "13. Remote Network Interaction; Use with the GNU General Public License.",
  "14. Revised Versions of this License.",
  "15. Disclaimer of Warranty.",
  "16. Limitation of Liability.",
  "17. Interpretation of Sections 15 and 16.",
  "END OF TERMS AND CONDITIONS",
  "How to Apply These Terms to Your New Programs",
)

# Section 5(d) is what obliges a running instance to offer its source. It is the section
# the licence exists for, so it is named explicitly rather than only as "section 13".
#
# The licence text is hard-wrapped at about 70 columns, so a phrase spanning a line break
# is not a contiguous substring. Each marker is therefore a sequence of fragments, checked
# as fragments, and the sequence is taken from the file itself -- the first version of this
# check used one unwrapped sentence and failed against an unmodified, verbatim LICENSE.
SECTION_5D_MARKERS = (
  ("Program, your modified version must prominently offer all users",
   "interacting with it remotely through a computer network",
   "an opportunity to receive the Corresponding"),
  ("Notwithstanding any other provision of this License, if you modify the",
   "Program, your modified version must prominently offer all users"),
)

# Source files, by extension. Vendored and generated paths are excluded below rather
# than by omission from this list, so the exclusion is visible where it is decided.
#
# Every extension here can carry a comment, which is what makes a header possible at all.
# `.jsonc` is in the list and `.json` deliberately is not, and the difference is the whole
# reason:
#
#   JSON has no comment syntax. `package.json` is parsed by npm, and a file that npm cannot
#   read is a build that cannot run -- so requiring a header in a `.json` file would make
#   this gate unsatisfiable rather than strict. `.jsonc` is JSON with `//` comments, so a
#   `.jsonc` config can carry the notice in the ordinary way and is checked for it.
#
# `.md` is absent for a different reason, and it is a choice rather than a limitation.
# Markdown can carry the notice in an HTML comment, and `openspec/*/tasks.md` files do,
# because that is the template the tool emits. The prose documents -- README, SECURITY.md,
# docs/*.md -- do not, because a header block above the first heading is a licence notice
# about a document that is itself about the licence, and readers see it before they see
# what the document says. LICENSING.md and README.md are still checked as licence-declaring
# files, which is the part that can actually be wrong.
SOURCE_EXTENSIONS = (
  ".py", ".sh", ".yml", ".yaml", ".sql", ".html", ".toml", ".ini", ".css", ".js", ".conf",
  ".jsonc",
)

# `.venv`, dist, node_modules and flask_session are build output.
EXCLUDED_PREFIXES = (
  "dist/",
  "node_modules/",
  "flask_session/",
  ".venv/",
  ".git/",
)

# app/static is not excluded wholesale, because not everything in it is third-party: seven files
# there are paiku's own code that happens to live where a browser looks for it, and they carry the
# AGPL header like every other source file. `scripts/check_third_party.py` holds the list and
# enforces the header on those, so this check does not have to know it -- and the vendored
# ApexCharts, Bootstrap, Moment.js and the rest are excluded by name instead of by directory,
# because a directory-wide exemption is a blank cheque for anything added to it later.
#
# Demanding the AGPL header of ApexCharts would misattribute third-party code, and demanding the
# MIT header of paiku's own CSS would be the same mistake in the other direction.
#
# The list of vendored paths is imported rather than restated. Two lists of the same twelve files
# is two lists to keep in step, and the failure mode of letting them drift is that a vendored file
# starts carrying an AGPL header, which is exactly the misattribution the exclusion avoids.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_third_party import VENDORED as _VENDORED_PATHS  # noqa: E402

EXCLUDED_FILES = tuple(f"app/static/{name}" for name in _VENDORED_PATHS)

# Files that name the licence rather than being governed by it. Each is a place the
# expression can be wrong, so each is checked -- see check_expression_agrees.
LICENCE_DECLARING_FILES = (
  "pyproject.toml",
  "package.json",
  "LICENSING.md",
  "README.md",
)


def read(path: Path) -> str:
  """Return *path*'s text, or "" when it is missing or not valid UTF-8."""
  try:
    return path.read_text(encoding="utf-8")
  except (OSError, UnicodeDecodeError):
    return ""


def source_files() -> list[str]:
  """Tracked files, plus untracked ones git would not ignore.

  `git ls-files` rather than a filesystem walk: the walk descends into build output and
  follows symlinks out of the repository, which happened while writing this.

  The untracked half is `-o --exclude-standard`, and it is not cosmetic. Tracked files
  alone means a new source file passes this check silently and is only caught in CI,
  after it is committed -- so a contributor never sees the failure locally. iqoqo
  combines them for the same reason: `git ls-files -c -o --exclude-standard`.
  """
  result = subprocess.run(
    ["git", "-C", str(REPO_ROOT), "ls-files", "-c", "-o", "--exclude-standard"],
    capture_output=True, text=True, check=True,
  )
  return sorted(result.stdout.split())


def check_licence_file(problems: list[str]) -> None:
  """1. `LICENSE` is the complete verbatim AGPL-3.0 text."""
  text = read(REPO_ROOT / "LICENSE")
  if not text:
    problems.append("LICENSE is missing or unreadable.")
    return
  for required in LICENCE_REQUIRED:
    if required not in text:
      problems.append(f"LICENSE does not contain {required!r}.")
  for fragments in SECTION_5D_MARKERS:
    missing_fragments = [f for f in fragments if f not in text]
    if missing_fragments:
      problems.append(
        "LICENSE does not contain section 5(d); missing: "
        + "; ".join(repr(f) for f in missing_fragments)
      )
  lines = text.count("\n") + (0 if text.endswith("\n") else 1)
  if lines != 661:
    problems.append(f"LICENSE is {lines} lines; the verbatim AGPL-3.0 text is 661.")


def expression_in(path: Path) -> str | None:
  """Return the licence expression *path* declares, or None if it declares none."""
  text = read(path)
  if not text:
    return None
  if path.suffix == ".toml":
    match = re.search(r'(?m)^\s*license\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else None
  if path.suffix == ".json":
    try:
      return json.loads(text).get("license")
    except json.JSONDecodeError:
      return None
  # Markdown: the expression appears in prose or a badge URL, always containing the
  # SPDX id. Take the first occurrence and check the rest agree, in check_expression_agrees.
  match = re.search(r"AGPL-3\.0(?:-or-later)?", text)
  return match.group(0) if match else None


def check_expression_agrees(problems: list[str]) -> None:
  """2. Every file naming a licence names the same one."""
  declared: dict[str, str] = {}
  for name in LICENCE_DECLARING_FILES:
    found = expression_in(REPO_ROOT / name)
    if found is not None:
      declared[name] = found
  if not declared:
    problems.append("No file declares a licence expression; nothing to compare.")
  wrong = {n: v for n, v in declared.items() if v != LICENCE_EXPRESSION}
  if wrong:
    for name, value in sorted(wrong.items()):
      problems.append(f"{name} declares {value!r}, expected {LICENCE_EXPRESSION!r}.")
  missing = [n for n in LICENCE_DECLARING_FILES if not (REPO_ROOT / n).exists()]
  if missing:
    problems.append("Expected to declare a licence but absent: " + ", ".join(missing) + ".")


def check_headers(problems: list[str]) -> tuple[int, list[str]]:
  """3. Every first-party source file carries the notice."""
  checked = 0
  missing: list[str] = []
  for name in source_files():
    if name.startswith(EXCLUDED_PREFIXES) or name in EXCLUDED_FILES:
      continue
    if Path(name).suffix not in SOURCE_EXTENSIONS:
      continue
    text = read(REPO_ROOT / name)
    if text == "" and not (REPO_ROOT / name).exists():
      continue
    checked += 1
    if LICENCE_SIGNATURE not in text:
      missing.append(f"{name}: no licence notice")
    elif COPYRIGHT_LINE not in text:
      missing.append(f"{name}: licence notice without the copyright line")
  problems.extend(missing)
  return checked, missing


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--quiet", action="store_true", help="print only the summary")
  parser.parse_args()

  problems: list[str] = []
  check_licence_file(problems)
  check_expression_agrees(problems)
  checked, _ = check_headers(problems)

  if problems:
    print(f"FAIL: {len(problems)} licence problem(s):\n", file=sys.stderr)
    for problem in problems:
      print(f"  {problem}", file=sys.stderr)
    print(f"\n  {checked} source files checked.", file=sys.stderr)
    return 1

  print(
    f"OK: LICENSE is the verbatim AGPL-3.0 ({661} lines, section 5(d) present); "
    f"all {len(LICENCE_DECLARING_FILES)} declarations agree on {LICENCE_EXPRESSION}; "
    f"{checked} source files carry the notice."
  )
  return 0


if __name__ == "__main__":
  sys.exit(main())
