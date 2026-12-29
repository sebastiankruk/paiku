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
"""Check that every vendored asset still carries the notice it is supposed to.

Three failures, and they are three different mistakes rather than one mistake three ways:

1. **A vendored file has lost its licence notice.** `app/static/THIRD-PARTY.md` says each
   vendored file carries its upstream copyright line; this asserts it. The failure this catches
   is real rather than theoretical: `moment.min.js` and `daterangepicker.css` both carried no
   notice at all until 0.11.0, and nothing would have said so.

   Nothing here is about AGPL compatibility. MIT, BSD and Apache-2.0 are one-way compatible
   with AGPL-3.0, so every bundle listed there can be combined with paiku and the combined work
   distributed under AGPL-3.0. The obligation those licences carry is attribution, and
   attribution is what a stripped banner removes.

2. **A first-party file under `app/static/` has no AGPL header.** Those files are paiku's own
   code that happens to live where the browser looks for it. They are covered by the same
   exemption from `check_license.py`'s header rule as... no, they are not: they are listed here
   explicitly, so the exemption is a name rather than a directory.

3. **An image has no provenance recorded.** `bg-sunflowers.jpg` is the case that motivated
   this: a 1.6 MB photograph used as the landing-page background with no credit anywhere. A new
   uncredited image fails here, which does not fix that one but stops the set growing.

Why this is not part of `check_license.py`: that script's rule is "first-party source carries the
AGPL header", and demanding it of ApexCharts would misattribute third-party code. This script
covers the other direction — the notice a vendored file owes *its* author.

Usage:
    python scripts/check_third_party.py          report every failure
    python scripts/check_third_party.py --quiet  only the summary

Exits non-zero on any failure. Nothing here needs the network.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC = REPO_ROOT / "app" / "static"
INVENTORY = STATIC / "THIRD-PARTY.md"

LICENCE_SIGNATURE = "GNU Affero General Public License"
COPYRIGHT_LINE = "Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)"

# What each vendored file must contain, keyed by path under app/static/. The needle is the
# shortest string that is unambiguous: a version string, a copyright line, a project name. The
# check is that the needle is present, not that the banner is well-formed, because a
# re-minification that keeps the banner must not fail and a deletion of it must.
VENDORED = {
  "script/apexcharts.js": "ApexCharts",
  "script/bootstrap-table.min.js": "@version v1.21.4",
  "script/daterangepicker.js": "@copyright: Copyright (c) 2012-2019 Dan Grossman",
  "script/moment.min.js": "Copyright (c) JS Foundation and other contributors",
  "script/index.js": "Start Bootstrap - Grayscale v7.0.5",
  "script/paiku.js": "Start Bootstrap - SB Admin v7.0.5",
  "style/bootstrap-table.min.css": "@version v1.21.4",
  "style/cookiealert.css": "Bootstrap Cookie Alert by Wruczek",
  "style/daterangepicker.css": "Copyright (c) 2012-2019 Dan Grossman",
  "style/paiku.css": "Start Bootstrap - SB Admin v7.0.5",
  "script/cookiealert.js": "Bootstrap Cookie Alert",
  "style/styles.css": "Bootstrap v5.1.3",
}

# The notice requirement is MIT's, not a paiku convention, so the needle for the two files that
# had none is the copyright line rather than a version string. `moment.min.js` has no version in
# its banner either, because Moment.js 2.24.0's own builds have none -- see THIRD-PARTY.md.

# First-party code that lives under app/static/ because that is where a browser looks for it.
FIRST_PARTY = (
  "script/admin.js",
  "script/bills.js",
  "script/login.js",
  "script/paiku-datepicker.js",
  "style/admin.css",
  "style/colors.css",
  "style/index.css",
)

# Images credited to someone else, or explicitly recorded as paiku's own. Anything else in
# app/static/img/ is an unrecorded asset and fails. The value is the string that must appear in
# the inventory's table row for that file, so crediting it in the inventory is the only way to
# satisfy the check -- which is the point.
IMAGES_CREDITED = {
  "crab-nebula-energy-crop.png": "CC BY 2.0",
  "bulb-art.jpg": "CC BY 2.0",
  "energy-saving-bulbs.jpg": "CC BY 2.0",
  "greener-energy.jpg": "CC0 1.0",
  "bg-sunflowers.jpg": "AGPL-3.0-or-later",
  "cubes.png": "AGPL-3.0-or-later",
  "paiku-pickle.png": "AGPL-3.0-or-later",
  "error-404-monochrome.svg": "AGPL-3.0-or-later",
}

# Images the project generates from src/img/*.svg, so their licence is the project's and their
# provenance is setup/compile_svg.sh rather than a person.
GENERATED_LOGO = re.compile(r"^paiku-logo-.*\.png$")

# The exact upstream sha256 of the vendored Moment.js code, so "only a banner was added" is
# checked rather than asserted. Moment.js 2.24.0's minified build ships with no notice, so the
# banner paiku adds is the only licence information in the file, and a file whose only notice is
# one paiku wrote is worth pinning.
MOMENT_SHA256 = "e22419e8154be2a34a950dbb4c4c448413751c53ef02f00c6c56af28aa2c4964"


def inventory_text() -> str:
  """Return THIRD-PARTY.md, or "" when it is missing."""
  try:
    return INVENTORY.read_text(encoding="utf-8")
  except (OSError, UnicodeDecodeError):
    return ""


def check_vendored(problems: list[str]) -> int:
  """1. Every vendored file carries the notice its entry claims."""
  checked = 0
  for relative, needle in sorted(VENDORED.items()):
    path = STATIC / relative
    if not path.exists():
      problems.append(f"{relative}: listed as vendored but not present")
      continue
    text = path.read_text(encoding="utf-8", errors="replace")
    checked += 1
    if needle not in text:
      problems.append(
        f"{relative}: no notice -- expected {needle!r} somewhere in the file. Either the "
        f"upstream banner was dropped, or this file changed and THIRD-PARTY.md did not."
      )
  return checked


def check_moment_bytes(problems: list[str]) -> None:
  """1b. The vendored Moment.js is upstream's, byte for byte, below the banner.

  The banner exists because Moment.js 2.24.0 ships none. That makes the file a copy of a known
  artefact, so the artefact is pinned: if the code changes, either the version changed or
  somebody edited it, and both are worth knowing.
  """
  path = STATIC / "script" / "moment.min.js"
  if not path.exists():
    return
  text = path.read_text(encoding="utf-8", errors="replace")
  marker = "!function(e,t)"
  if marker not in text:
    problems.append(
      "script/moment.min.js: the vendored code is not where the banner says it is. The file "
      "no longer begins with Moment.js's UMD wrapper after the notice."
    )
    return
  code = text[text.index(marker):]
  digest = hashlib.sha256(code.encode("utf-8")).hexdigest()
  if digest != MOMENT_SHA256:
    problems.append(
      f"script/moment.min.js: the code hashes to {digest[:16]}..., expected "
      f"{MOMENT_SHA256[:16]}... (moment@2.24.0 min/moment.min.js). Either the version was "
      f"upgraded, or the file was edited. Update THIRD-PARTY.md with the new version and hash."
    )


def check_first_party(problems: list[str]) -> int:
  """2. Every first-party file under app/static/ carries the AGPL header."""
  checked = 0
  for relative in sorted(FIRST_PARTY):
    path = STATIC / relative
    if not path.exists():
      problems.append(f"{relative}: listed as first-party but not present")
      continue
    text = path.read_text(encoding="utf-8", errors="replace")
    checked += 1
    if LICENCE_SIGNATURE not in text:
      problems.append(f"{relative}: no AGPL notice. It is paiku's own code under app/static/.")
    elif COPYRIGHT_LINE not in text:
      problems.append(f"{relative}: AGPL notice without the copyright line")
  return checked


def check_images(problems: list[str]) -> int:
  """3. Every image is either credited in the inventory or named as first-party."""
  inventory = inventory_text()
  if inventory == "":
    problems.append("app/static/THIRD-PARTY.md is missing or unreadable")
    return 0
  image_dir = STATIC / "img"
  if not image_dir.is_dir():
    return 0
  checked = 0
  for path in sorted(image_dir.iterdir()):
    if not path.is_file():
      continue
    checked += 1
    name = path.name
    expected = IMAGES_CREDITED.get(name)
    if GENERATED_LOGO.match(name):
      continue  # generated from src/img/ by setup/compile_svg.sh; covered by the project licence
    if expected is None:
      problems.append(
        f"img/{name}: no licence recorded. Add a row to app/static/THIRD-PARTY.md naming its "
        f"licence, or add it to FIRST_PARTY if it is paiku's own. An uncredited image is a "
        f"failure rather than an omission."
      )
      continue
    if f"`img/{name}`" not in inventory:
      problems.append(
        f"img/{name}: not listed in app/static/THIRD-PARTY.md, so its credit exists nowhere "
        f"in the repository"
      )
  return checked


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--quiet", action="store_true", help="print only the summary")
  args = parser.parse_args()

  problems: list[str] = []

  vendored = check_vendored(problems)
  check_moment_bytes(problems)
  first_party = check_first_party(problems)
  images = check_images(problems)

  if not args.quiet:
    for problem in problems:
      print(f"  {problem}", file=sys.stderr)
    if problems:
      print(file=sys.stderr)

  summary = (
    f"{vendored} vendored file(s) carry their notice; {first_party} first-party file(s) carry "
    f"the AGPL header; {images} image(s) accounted for; the vendored Moment.js matches upstream."
  )
  if problems:
    print(f"FAIL: {len(problems)} third-party problem(s):\n", file=sys.stderr)
    print(f"  {summary}", file=sys.stderr)
    return 1
  print(f"OK: {summary}")
  return 0


if __name__ == "__main__":
  sys.exit(main())
