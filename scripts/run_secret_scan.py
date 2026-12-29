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
"""Scan the repository for credentials, and fail when it cannot be scanned.

Two scans, because they catch different mistakes:

1. **Full history** — ``gitleaks git``. A credential committed once and removed in the next commit
   is in the history and not in the tree, and a tree-only scan reports the tree as clean. This is
   the scan that catches a secret that was pushed and then deleted.
2. **The working tree** — ``gitleaks dir``. An uncommitted credential is the common case, and
   ``git`` cannot see it because there is no commit yet. This is the scan that catches the secret
   before it is pushed.

Why a wrapper rather than calling gitleaks straight from CI: **failing closed**. A CI step that
cannot find gitleaks and exits 0 has reported a green build over an unexamined repository, which
is worse than no scan, because it is a green build nobody will look at again. This script exits
non-zero when the scanner is missing, when its version is not the pinned one, and when either scan
fails — and says which of those happened.

The pin exists because the rule set is part of the gate. gitleaks adds rules between releases, so
an unpinned scanner means the gate's meaning changes without a commit in this repository. The
pin is checked rather than enforced by installation: a mismatch is a hard failure naming both
versions, so upgrading is a deliberate act with its new findings read rather than silenced.

The scan's boundary is what git would commit. gitleaks skips gitignored paths, so `.context/`,
`.agent/`, `.caim/`, `dist/` and `.venv/` are not scanned — which is correct, since a gitignored
path cannot be committed and therefore cannot leak from this repository. It is also why a
``.context`` symlink pointing outside the repository does not make the scan's result depend on
what is on the other end of it.

Usage:
    python scripts/run_secret_scan.py           scan history and working tree
    python scripts/run_secret_scan.py --tree    only the working tree
    python scripts/run_secret_scan.py --history only the full history

Exits non-zero on any finding, on a missing scanner, and on a version mismatch.
Nothing here needs the network.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# The version the rules were read against. Raise it with a commit that also re-reads the
# findings, not on its own: a new gitleaks is a new set of rules, and the point of pinning is
# that a rule appearing is a decision someone makes rather than something that happens on a
# Tuesday.
PINNED_VERSION = "8.30.1"

# What to do when the scanner is absent. `gitleaks` is a single static binary with no runtime
# dependencies, so this is the whole installation instruction, and it is a version and an
# architecture rather than "see the docs".
INSTALL_HINT = (
  "gitleaks is one static binary, with no runtime dependencies:\n"
  "    https://github.com/gitleaks/gitleaks/releases/tag/v{PIN}\n"
  "  Download gitleaks_{PIN}_linux_x64.tar.gz (or darwin_arm64) and put the binary on PATH."
)

# `gitleaks version` prints `8.30.1`, sometimes with a commit hash after it.
VERSION_PATTERN = re.compile(r"(\d+\.\d+\.\d+)")


class ScannerMissing(Exception):
  """The scanner is not installed, so nothing was examined."""


class ScannerVersion(Exception):
  """The scanner is present but is not the pinned version."""


def find_scanner() -> str:
  """Return the gitleaks binary's path, or raise `ScannerMissing`.

  Raises:
    ScannerMissing: gitleaks is not on PATH.
  """
  path = shutil.which("gitleaks")
  if path is None:
    raise ScannerMissing(INSTALL_HINT.format(PIN=PINNED_VERSION))
  return path


def scanner_version(executable: str) -> str:
  """Return the scanner's version string.

  Args:
    executable: Path to the gitleaks binary.

  Returns:
    str: The version, or an empty string if it could not be determined.
  """
  try:
    result = subprocess.run(
      [executable, "version"], capture_output=True, text=True, timeout=30, check=False
    )
  except (subprocess.SubprocessError, OSError):
    return ""
  match = VERSION_PATTERN.search(result.stdout + result.stderr)
  return match.group(1) if match else ""


def run(executable: str, *arguments: str) -> tuple[int, str]:
  """Run the scanner and return its exit status and combined output.

  Args:
    executable: Path to the gitleaks binary.
    *arguments: Arguments to pass, after the executable.

  Returns:
    tuple: The exit status and the scanner's stdout and stderr together.
  """
  result = subprocess.run(
    [executable, *arguments], cwd=REPO_ROOT, capture_output=True, text=True, check=False
  )
  return result.returncode, (result.stdout + result.stderr)


def summarise(output: str) -> list[str]:
  """Pull the finding lines out of the scanner's output.

  gitleaks writes findings to stderr as `Finding: <rule> <file>:<line>`. Those lines are what the
  reader needs; the `INF scanned N commits` lines are not, and a failure message that leads with
  a byte count sends the reader looking for the problem in the wrong place.

  Args:
    output: The scanner's combined output.

  Returns:
    list: One line per finding, in the order the scanner reported them.
  """
  return [
    line.strip()
    for line in output.splitlines()
    if "Finding:" in line or "leaks found:" in line or "Secret:" in line
  ]


def scan(executable: str, label: str, arguments: list[str]) -> bool:
  """Run one scan and report it. Returns True when it was clean.

  Args:
    executable: Path to the gitleaks binary.
    label: What is being scanned, for the reader.
    arguments: Arguments to pass to the scanner.

  Returns:
    bool: True if the scan found nothing.
  """
  status, output = run(executable, *arguments)
  for line in summarise(output):
    print(f"  {line}", file=sys.stderr)
  if status == 0:
    print(f"OK: {label}: no credential found.")
    return True
  print(f"FAIL: {label}: gitleaks reported findings (exit {status}).", file=sys.stderr)
  print(file=sys.stderr)
  return False


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--tree", action="store_true", help="scan only the working tree")
  parser.add_argument("--history", action="store_true", help="scan only the full history")
  args = parser.parse_args()

  both = not args.tree and not args.history
  do_history = both or args.history
  do_tree = both or args.tree

  try:
    executable = find_scanner()
  except ScannerMissing as missing:
    print("FAIL: the secret scan did not run.", file=sys.stderr)
    print(f"  {missing}", file=sys.stderr)
    print(file=sys.stderr)
    print(
      "  This is reported as a failure rather than skipped on purpose. A scan that cannot run "
      "and\nexits 0 is a green build over a repository nobody looked at.",
      file=sys.stderr,
    )
    return 2

  found = scanner_version(executable)
  if found != PINNED_VERSION:
    print("FAIL: the secret scan did not run against the pinned rules.", file=sys.stderr)
    print(f"  pinned: {PINNED_VERSION}   found: {found or 'unreadable'}", file=sys.stderr)
    print(file=sys.stderr)
    print(
      "  The rules are part of this gate, so an unpinned scanner means the gate's meaning "
      "changes\n  without a commit here. Upgrade gitleaks, run this again, and read what the "
      "new rules\n  find before pinning them.",
      file=sys.stderr,
    )
    return 2

  print(f"gitleaks {found}")

  clean = True
  if do_history:
    # --redact so a finding's value is not echoed into a CI log. The fingerprint is in the
    # finding line and is enough to locate it.
    clean &= scan(executable, "full history", ["git", "--redact", "--no-banner"])
  if do_tree:
    clean &= scan(executable, "working tree", ["dir", ".", "--redact", "--no-banner"])

  if clean:
    print("OK: the secret scan is green.")
    return 0
  print(file=sys.stderr)
  print(
    "A finding is not necessarily a live credential. It is a string shaped like one, and the "
    "three\nreasons it is here are: a real secret to remove and rotate, a documented example "
    "to allow\nwith a stated reason, or a false positive to narrow with a path — never a "
    "rule to\noff. See docs/SECURITY.md.",
    file=sys.stderr,
  )
  return 1


if __name__ == "__main__":
  sys.exit(main())
