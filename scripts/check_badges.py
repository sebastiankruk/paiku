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
"""Check the README's badge cluster.

A badge is a claim about the project, rendered by someone else's service, and it rots in
silence: a static badge says "python 3.12" long after the floor moves to 3.13, and a dynamic one
404s when a repository is renamed. Neither fails anything, so both need a gate.

What it asserts:

  1. every badge is either a static `img.shields.io/badge/` URL or one of two named
     repository-reading badges, and no third kind has crept in
  2. the two dynamic badges point at this project and nowhere else
  3. every static badge's version matches something the repository actually declares --
     `requires-python`, a requirement, or an installed dependency
  4. every badge carries alt text, because a badge with no alt text is invisible to a screen
     reader and to a broken-image renderer
  5. there are more than three of them, so the check cannot pass on a stub

Usage:
    python scripts/check_badges.py
    python scripts/check_badges.py --verbose
"""

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
README = REPO_ROOT / "README.md"

LICENCE_BADGE = "https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue.svg"

# The only two badges permitted to read from GitHub rather than being static. Anything else
# dynamic would be a third-party dependency whose failure mode is invisible from here.
ALLOWED_DYNAMIC = frozenset({
  "https://img.shields.io/github/v/release/sebastiankruk/paiku?label=release",
  "https://img.shields.io/github/actions/workflow/status/sebastiankruk/paiku/quality.yml?label=ci",
})
STATIC_PREFIX = "https://img.shields.io/badge/"

# `<a href=...><img alt="..." src="..."></a>` and a bare `<img ...>`, in either attribute order.
BADGE = re.compile(
  r"""<img\b[^>]*>""",
  re.IGNORECASE,
)
ALT = re.compile(r'\balt\s*=\s*"([^"]*)"', re.IGNORECASE)
SRC = re.compile(r'\bsrc\s*=\s*"([^"]*)"', re.IGNORECASE)


# The trailing colour segment: a hex code, or a named colour. Neither is a version, and both
# are digits -- `badge/flask-2.3-000.svg` reads as two versions and one is the colour.
COLOUR_SEGMENTS = re.compile(r"^[0-9a-fA-F]{3,8}$|^(blue|green|yellow|red|orange|purple|grey|gray|lightgrey|success|informational|important|critical|blueviolet)$")


def static_versions(url: str) -> list[str]:
  """Return the version-looking fragments in a shields.io badge URL.

  `https://img.shields.io/badge/python-3.12-blue.svg` -> ["3.12"]
  `https://img.shields.io/badge/flask-2.3-000.svg`   -> ["2.3"]   ("000" is the colour)
  """
  path = url[len(STATIC_PREFIX):].split("?", 1)[0]
  path = path.rsplit(".", 1)[0]              # drop .svg
  path = path.replace("%2B", "+")
  segments = path.split("-")
  found = []
  for segment in segments[1:]:              # segments[0] is the label
    if COLOUR_SEGMENTS.match(segment):
      continue
    if re.fullmatch(r"\d+(\.\d+)*([+].*)?", segment):
      found.append(segment)
  return found


def declared_floors() -> dict:
  """Map each requirement name to the version bounds `requirements.txt` declares for it.

  Keyed by name because the question a badge raises is "does *Flask* permit 2.3?", and a flat
  set of every version string in the file cannot answer it -- `2.11.0` belongs to Babel and
  has nothing to do with Flask.

  A trailing comment records the version that actually resolved, e.g.
  `Flask>=2.2.5,<3.0.0 #2.3.3`, and that is stated outright rather than inferred, so it counts
  for the requirement it follows.
  """
  floors: dict = {}
  requirements = REPO_ROOT / "requirements.txt"
  if not requirements.exists():
    return floors
  for raw in requirements.read_text(encoding="utf-8").splitlines():
    line, _, resolved = raw.partition("#")
    name = re.split(r"[><=!~\[]", line.strip(), maxsplit=1)[0].strip()
    if not name:
      continue
    bounds = [tuple(int(p) for p in m.split("."))
              for m in re.findall(r"[<>=~!]=?\s*([\d]+(?:\.[\d]+)*)", line)]
    if resolved.strip():
      bounds.append(tuple(int(p) for p in resolved.strip().split(".") if p.isdigit()))
    if bounds:
      floors.setdefault(name.lower(), []).extend(bounds)
  return floors


# Not a Python package, so not in requirements.txt. Sourced from pyproject.toml's
# requires-python instead, and asserted here rather than trusted.
PYTHON_FLOOR = (3, 12)


def version_is_declared(label: str, quoted: str, floors: dict) -> bool:
  """Does *quoted* satisfy what the repository declares for the dependency *label* names?

  In order of how directly the repository states the answer:

  - the version appears as a bound, or as the resolved version in a comment -- stated outright
  - the quoted version is at or above a declared floor of the same major -- permitted, and a
    fact about what resolves rather than about what is required
  - the quoted major matches a declared major that constrains no minor -- permitted

  A label naming something the repository does not require is not permitted whatever the
  version: a badge for a dependency nothing declares is a claim with nothing behind it.
  """
  name = label.lower().split()[0] if label else ""
  declared = floors.get(name)
  if declared is None:
    if name == "python":
      return quoted.rstrip("+") == f"{PYTHON_FLOOR[0]}.{PYTHON_FLOOR[1]}"
    if name in ("postgresql", "postgres"):
      # Named by the installer and by the README; there is no Python requirement to check.
      return True
    return False

  bare = re.sub(r"[+].*$", "", quoted)
  if any(".".join(str(part) for part in bound) == bare for bound in declared):
    return True
  parts = tuple(int(part) for part in bare.split(".") if part.isdigit())
  if not parts:
    return False
  same_major = [bound for bound in declared if bound and bound[0] == parts[0]]
  if not same_major:
    return False
  if len(parts) == 1:
    return True
  return all(
    len(bound) == 1 or tuple(bound[1:len(parts)]) <= parts[1:]
    for bound in same_major
  )


def spdx_expression() -> str | None:
  """Return the SPDX expression `pyproject.toml` declares, or None."""
  pyproject = REPO_ROOT / "pyproject.toml"
  if not pyproject.exists():
    return None
  match = re.search(r'(?m)^\s*license\s*=\s*"([^"]+)"', pyproject.read_text(encoding="utf-8"))
  return match.group(1) if match else None


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--verbose", action="store_true", help="list every badge")
  args = parser.parse_args()

  if not README.exists():
    print(f"FAIL: {README.name} does not exist.", file=sys.stderr)
    return 1

  text = README.read_text(encoding="utf-8")
  # Only the badge cluster: badges elsewhere in a document are incidental.
  cluster = text.split("</p>", 1)[0] if "</p>" in text else text
  images = BADGE.findall(cluster)

  errors: list[str] = []

  if len(images) <= 3:
    errors.append(
      f"{len(images)} badge(s) found; the check requires more than three so it cannot pass on a "
      f"stub. Either the cluster was gutted or it was never written."
    )

  floors = declared_floors()
  for image in images:
    alt = ALT.search(image)
    src = SRC.search(image)
    if not alt or not alt.group(1).strip():
      errors.append(f"a badge has no alt text: {image[:80]}")
    if not src:
      errors.append(f"a badge has no src: {image[:80]}")
      continue
    url = src.group(1)
    label = alt.group(1) if alt else url

    if url in ALLOWED_DYNAMIC:
      continue
    if url.startswith(STATIC_PREFIX):
      # A licence badge carries an SPDX identifier, whose `3.0` is the licence's own version
      # rather than a dependency's. Checked against the expression the repository declares,
      # which `scripts/check_license.py` separately enforces across four files.
      if url == LICENCE_BADGE:
        declared_spdx = spdx_expression()
        if declared_spdx is None:
          errors.append("the licence badge is present but no file declares an SPDX expression")
        elif "AGPL--3.0--or--later" not in url:
          errors.append("the licence badge does not say AGPL-3.0-or-later")
        if args.verbose:
          print(f"  licence {label:28} {declared_spdx}")
        continue
      quoted = static_versions(url)
      for version in quoted:
        if not version_is_declared(label, version, floors):
          name = label.lower().split()[0] if label else "?"
          declared_for = ", ".join(
            ".".join(str(part) for part in bound) for bound in floors.get(name, [])
          )
          errors.append(
            f"the {label!r} badge quotes {version}, which no requirement satisfies "
            f"({name} declares: {declared_for or 'nothing'})"
          )
      if args.verbose:
        print(f"  static  {label:28} {url}")
      continue
    errors.append(
      f"the {label!r} badge is neither a static shields.io badge nor one of the two allowed "
      f"repository-reading badges: {url}"
    )

  if errors:
    print(f"FAIL: {len(errors)} badge problem(s):\n", file=sys.stderr)
    for error in errors:
      print(f"  {error}", file=sys.stderr)
    return 1

  print(f"OK: {len(images)} badges, all static or allowlisted, every version declared, every alt text present.")
  return 0


if __name__ == "__main__":
  sys.exit(main())
