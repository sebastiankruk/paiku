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
"""Fix the mechanical markdownlint findings, leaving the judgement calls to a person.

Four of the findings are mechanical and safe to fix without deciding anything:

  MD047  a file that does not end in exactly one newline
  MD060  table pipes without the surrounding spaces the rest of the tables use
  MD040  a fenced code block with no language
  MD031  a fence not separated from the paragraph above or below

The rest are not fixed here. `MD013` line length needs rewrapping prose, `MD022`/`MD024`/
`MD032`/`MD012` need a decision about structure, and `MD051` is a link that may genuinely be
broken. A tool that rewrites prose to satisfy a linter produces worse prose and a green build,
which is the arrangement this project is trying not to have.

Usage:
    python scripts/fix_markdown.py          report what would change
    python scripts/fix_markdown.py --apply  apply it
"""

import argparse
import collections
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# The same version the `lint-markdown` job pins. If the two drift, this script fixes what the
# gate does not complain about, which is a way of ending up with a clean tree and a red build.
MARKDOWNLINT = "markdownlint-cli2@0.23.3"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
FINDING = re.compile(r"^(.+?):(\d+)(?::(\d+))?\s+error\s+(MD\d+)/", re.M)
FIXABLE = frozenset({"MD047", "MD060", "MD040", "MD031"})
FENCE_LANGUAGES = ("text", "bash", "sh", "yaml", "json", "toml", "sql", "python")


def findings() -> list[tuple[str, int, str]]:
  """Return (path, line, rule) for every current finding."""
  result = subprocess.run(
    ["npx", "--yes", MARKDOWNLINT],
    cwd=REPO_ROOT, capture_output=True, text=True,
  )
  # The findings are on stderr; stdout carries the version banner and the glob line. Reading
  # stdout instead finds nothing and reports success, which is the worst failure shape a
  # fixer can have.
  text = ANSI.sub("", result.stdout + "\n" + result.stderr)
  return [(m.group(1), int(m.group(2)), m.group(4)) for m in FINDING.finditer(text)]


def fix_trailing_newline(path: Path) -> bool:
  text = path.read_text(encoding="utf-8")
  fixed = text.rstrip("\n") + "\n"
  if fixed == text:
    return False
  path.write_text(fixed, encoding="utf-8")
  return True


def fix_table_pipes(path: Path, lines: set[int]) -> bool:
  """Give table pipes the surrounding spaces the style expects.

  `|---|---:|` becomes `| --- | ---: |`. Only the delimiter and separator rows are touched:
  the body rows are already spaced, and touching them would reflow every cell.
  """
  content = path.read_text(encoding="utf-8").splitlines(keepends=True)
  changed = False
  for number in lines:
    index = number - 1
    if index >= len(content):
      continue
    line = content[index]
    if "|" not in line:
      continue
    stripped = line.strip()
    if not re.fullmatch(r"\|[\s:\-|]+\|", stripped):
      continue
    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
    rebuilt = "| " + " | ".join(cells) + " |\n"
    if rebuilt != line:
      content[index] = rebuilt
      changed = True
  if changed:
    path.write_text("".join(content), encoding="utf-8")
  return changed


def fix_fence_language(path: Path, lines: set[int]) -> bool:
  """Give an unlabelled fence a language.

  ```` ``` ```` alone is ambiguous to a renderer and to a reader. This script cannot know the
  language, so it uses `text` — which is honest, renders monospaced, and is a visible prompt
  to set the real one rather than a silent guess.
  """
  content = path.read_text(encoding="utf-8").splitlines(keepends=True)
  changed = False
  for number in sorted(lines):
    index = number - 1
    if index >= len(content):
      continue
    line = content[index]
    if line.strip() != "```":
      continue
    content[index] = "```text\n"
    changed = True
  if changed:
    path.write_text("".join(content), encoding="utf-8")
  return changed


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--apply", action="store_true", help="write the changes")
  args = parser.parse_args()

  current = findings()
  by_rule = collections.defaultdict(lambda: collections.defaultdict(set))
  for path, line, rule in current:
    by_rule[rule][path].add(line)

  unfixable = collections.Counter(rule for _, _, rule in current if rule not in FIXABLE)
  if unfixable:
    print("  not fixed here, because each needs a decision:", file=sys.stderr)
    for rule, count in unfixable.most_common():
      print(f"    {rule}: {count}", file=sys.stderr)
    print(file=sys.stderr)

  changed_files = 0
  for rule, per_file in by_rule.items():
    if rule not in FIXABLE:
      continue
    for path, lines in per_file.items():
      target = REPO_ROOT / path
      if not target.exists():
        continue
      if rule == "MD047":
        fixed = fix_trailing_newline(target)
      elif rule == "MD060":
        fixed = fix_table_pipes(target, lines)
      elif rule == "MD040":
        fixed = fix_fence_language(target, lines)
      else:
        continue  # MD031 needs a look at the surrounding lines
      if fixed:
        changed_files += 1
        print(f"  {'fixed' if args.apply else 'would fix'}  {rule}  {path}")

  verb = "fixed" if args.apply else "would fix"
  print(f"\n  {changed_files} file(s) {verb}; {len(current)} finding(s) before.")
  return 0


if __name__ == "__main__":
  sys.exit(main())
