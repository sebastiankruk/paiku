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
"""Fail if a built backend Docker image exceeds deploy/image-size-budget.txt."""
import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BUDGET_FILE = REPO_ROOT / 'deploy' / 'image-size-budget.txt'


def read_budget_mb(path: Path = BUDGET_FILE) -> float:
  for raw in path.read_text(encoding='utf-8').splitlines():
    line = raw.strip()
    if line and not line.startswith('#'):
      return float(line)
  raise ValueError(f'No numeric budget found in {path}')


def image_size_mb(image: str) -> float:
  res = subprocess.run(
    ['docker', 'image', 'inspect', '--format', '{{.Size}}', image],
    capture_output=True, text=True, check=True,
  )
  return int(res.stdout.strip()) / (1024 * 1024)


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--image', required=True)
  parser.add_argument('--budget-file', type=Path, default=BUDGET_FILE)
  args = parser.parse_args()
  budget = read_budget_mb(args.budget_file)
  actual = image_size_mb(args.image)
  if actual > budget:
    print(f'FAIL: {args.image} is {actual:.1f} MB (budget: {budget:.1f} MB)', file=sys.stderr)
    return 1
  print(f'OK: {args.image} is {actual:.1f} MB (budget: {budget:.1f} MB)')
  return 0


if __name__ == '__main__':
  sys.exit(main())
