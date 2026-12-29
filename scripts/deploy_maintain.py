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
"""Inspect or prune stale backup/temp debris inside a deployment directory."""
import argparse
import sys
from pathlib import Path

DEBRIS_PATTERNS = ('*.bak', '*.bak.*', '*.tmp', '.env.*.tmp')


def find_debris(target: Path) -> list[Path]:
  found: list[Path] = []
  for pat in DEBRIS_PATTERNS:
    found.extend(sorted(target.glob(pat)))
  return found


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('target', type=Path)
  parser.add_argument('--prune', action='store_true', help='Delete discovered debris files')
  args = parser.parse_args()
  debris = find_debris(args.target.resolve())
  if not debris:
    print(f'OK: no debris found in {args.target}')
    return 0
  for item in debris:
    if args.prune:
      item.unlink(missing_ok=True)
      print(f'PRUNED: {item}')
    else:
      print(f'DEBRIS: {item}')
  return 0


if __name__ == '__main__':
  sys.exit(main())
