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
"""The project's version tool.

One declaration, one tool. `pyproject.toml`'s `[project] version` is canonical;
`version.py`, `package.json` and `package-lock.json` are generated from it, and
this tool refuses a version that moves backwards.

Usage:
    python scripts/version.py                     # read, check, change nothing
    python scripts/version.py show                # print the canonical version
    python scripts/version.py set 0.11.0          # set an explicit version
    python scripts/version.py bump patch          # patch | minor | major
    python scripts/version.py sync                # regenerate, no version change
    python scripts/version.py check               # verify every declaration agrees

Every write is a plain file write. This tool never runs `git add` and never
commits: staging a version bump behind the author's back is how a generated file
ends up half-committed and the drift becomes invisible. What to commit is the
author's decision, made in the same commit as the code it describes.
"""

import argparse
import json
import re
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PYPROJECT = REPO_ROOT / "pyproject.toml"
VERSION_PY = REPO_ROOT / "version.py"
PACKAGE_JSON = REPO_ROOT / "package.json"
PACKAGE_LOCK = REPO_ROOT / "package-lock.json"
CLI_PYPROJECT = REPO_ROOT / "cli" / "pyproject.toml"
CLI_INIT_PY = REPO_ROOT / "cli" / "paiku_cli" / "__init__.py"
CHANGELOG = REPO_ROOT / "CHANGELOG.md"

# The marker every generated file carries, so a reader opening it knows not to edit it
# and the check below can prove the marker was not deleted along with an edit.
GENERATED_MARKER = "GENERATED FILE"

# The licence header is in the template, not added afterwards. It was missing until the 0.11.0
# release gate caught it: the file is generated, so every regeneration dropped the header again,
# and `scripts/check_license.py` -- which reads the working tree rather than the commit range --
# failed the release. A generated file that is also a source file needs the header in the
# generator, or it will be missing on every future version too.
VERSION_PY_TEMPLATE = """#!/usr/bin/env python3
# encoding: utf-8
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This file is part of the paiku project.
#
# paiku is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# paiku is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with paiku. If not, see <https://www.gnu.org/licenses/>.
#
# {marker} -- DO NOT EDIT.
#
# Regenerate with:  python scripts/version.py sync
#
# The canonical version is `version` in pyproject.toml [project]. This file is an
# output of that declaration, and `python scripts/version.py check` fails if it
# disagrees with it.

{version_line}
"""

# JSON has nowhere to put a comment, so the marker is a key. npm ignores keys it
# does not know, and a reader opening the file in a diff sees it on the line above
# the version it explains.
PACKAGE_JSON_MARKER = (
    "Generated from pyproject.toml [project].version by `python scripts/version.py sync`. "
    "Do not edit the version field by hand; run that command instead."
)

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
COMMANDS = {"check", "show", "sync"}

# The declaration line is assembled at write time rather than written literally in the
# template above: this file is scanned for unmarked version declarations like any other
# source file, and a literal `VERSION = "..."` placeholder in the generator would be
# read as a second declaration of a version that is not the canonical one.
VERSION_LINE_TEMPLATE = 'VERSION = "{version}"'

# Shapes that count as declaring a version. Only literal values are matched, so the
# patterns inside this file (which are patterns, not versions) cannot match themselves.
PY_DECLARATION = re.compile(r"""^\s*VERSION\s*=\s*["']([^"']+)["']""", re.MULTILINE)
TOML_DECLARATION = re.compile(r"""^\s*version\s*=\s*["']([^"']+)["']""", re.MULTILINE)
JSON_DECLARATION = re.compile(r'^\s*"version"\s*:\s*"([^"]+)"', re.MULTILINE)
SH_DECLARATION = re.compile(r"""^\s*(?:export\s+)?VERSION\s*=\s*['"]?([^\s'"]+)""", re.MULTILINE)

DECLARATION_BY_SUFFIX = {
    ".json": JSON_DECLARATION,
    ".toml": TOML_DECLARATION,
    ".sh": SH_DECLARATION,
}

# Checked for a second, unmarked source of truth. Markdown and workflow files are
# excluded on purpose: documentation quotes versions as examples and a workflow
# names a branch, and neither is a declaration the application reads.
SCANNED_SUFFIXES = {".py", ".toml", ".json", ".ini", ".cfg", ".sh"}
SCANNED_SKIP_DIRS = {
    ".git",
    ".build",
    ".context",
    ".agent",
    ".opencode",
    "build",
    "dist",
    "node_modules",
    "openspec",
    "scratch",
}


def fail(message: str, *more: str) -> None:
  """Print a message per line to stderr and exit non-zero.

  Every disagreement is printed, not just the first one: a gate that reports one
  problem per run turns a three-file mistake into three runs.

  Args:
      message (str): The first line of the failure.
      *more (str): Further lines of the same failure.
  """
  for line in (message, *more):
    print(f"FAIL: {line}", file=sys.stderr)
  sys.exit(1)


def parse_semver(version: str) -> tuple:
  """Split a three-component version.

  Args:
      version (str): A version such as ``0.10.0``.

  Returns:
      tuple: ``(major, minor, patch)`` as ints.

  Raises:
      SystemExit: If *version* is not ``MAJOR.MINOR.PATCH``.
  """
  match = SEMVER.match(version)
  if not match:
    fail(
      f"'{version}' is not a semantic version.",
      "Expected three numeric components, for example 0.10.0.",
    )
  return int(match.group(1)), int(match.group(2)), int(match.group(3))


def read_canonical() -> str:
  """Read the canonical version from ``pyproject.toml``.

  Returns:
      str: The declared version.
  """
  try:
    with open(PYPROJECT, "rb") as fh:
      data = tomllib.load(fh)
  except FileNotFoundError:
    fail(f"{PYPROJECT} not found; there is no canonical version to read.")
  return str(data.get("project", {}).get("version", ""))


def bump(current: str, part: str) -> str:
  """Return *current* with one component incremented.

  The minor and major bumps reset the components to their right, which is what
  makes the increment mean something: at ``0.x`` a minor bump is where breaking
  changes go (see docs/RELEASE_PROCESS.md).

  Args:
      current (str): The version being bumped.
      part (str): ``major``, ``minor`` or ``patch``.

  Returns:
      str: The new version.
  """
  major, minor, patch = parse_semver(current)
  if part == "major":
    return f"{major + 1}.0.0"
  if part == "minor":
    return f"{major}.{minor + 1}.0"
  if part == "patch":
    return f"{major}.{minor}.{patch + 1}"
  fail(f"Unknown increment '{part}'. Use major, minor or patch.")


def require_not_lower(current: str, proposed: str) -> None:
  """Refuse a version that moves backwards.

  Args:
      current (str): The canonical version.
      proposed (str): The requested version.

  Raises:
      SystemExit: If *proposed* is lower than *current*.
  """
  if parse_semver(proposed) >= parse_semver(current):
    return
  fail(
    f"Refusing to move the version backwards: {current} -> {proposed}.",
    f"The canonical version in {PYPROJECT.relative_to(REPO_ROOT)} is {current}.",
    "Releases only move forwards. If the canonical version is itself wrong, set the",
    "correct one explicitly (python scripts/version.py X.Y.Z) and say why in the commit.",
  )


def write_canonical(new_version: str) -> bool:
  """Write *new_version* into ``pyproject.toml``.

  Args:
      new_version (str): The version to declare.

  Returns:
      bool: True if the file changed.
  """
  text = PYPROJECT.read_text(encoding="utf-8")
  updated, count = re.subn(
    r'(?m)^(version\s*=\s*")([^"]+)(")',
    rf"\g<1>{new_version}\g<3>",
    text,
    count=1,
  )
  if count == 0:
    fail(f"Could not find a version field in {PYPROJECT.relative_to(REPO_ROOT)}.")
  if updated == text:
    return False
  PYPROJECT.write_text(updated, encoding="utf-8")
  return True


def generate_version_py(version: str) -> bool:
  """Regenerate ``version.py`` from the canonical version.

  Args:
      version (str): The version to write.

  Returns:
      bool: True if the file changed.
  """
  content = VERSION_PY_TEMPLATE.format(
    marker=GENERATED_MARKER, version_line=VERSION_LINE_TEMPLATE.format(version=version)
  )
  if VERSION_PY.exists() and VERSION_PY.read_text(encoding="utf-8") == content:
    return False
  VERSION_PY.write_text(content, encoding="utf-8")
  return True


def declared_version_py() -> str:
  """Read the version ``version.py`` declares.

  Returns:
      str: The declared version, or an empty string if it cannot be read.
  """
  if not VERSION_PY.exists():
    return ""
  match = PY_DECLARATION.search(VERSION_PY.read_text(encoding="utf-8"))
  return match.group(1) if match else ""


def sync_cli_pyproject(version: str) -> bool:
  """Keep ``cli/pyproject.toml`` synchronized with the canonical version."""
  if not CLI_PYPROJECT.exists():
    return False
  text = CLI_PYPROJECT.read_text(encoding="utf-8")
  updated, count = re.subn(r'(?m)^(version\s*=\s*")([^"]+)(")', rf"\g<1>{version}\g<3>", text, count=1)
  if count == 0 or updated == text:
    return False
  CLI_PYPROJECT.write_text(updated, encoding="utf-8")
  return True


def declared_cli_pyproject() -> str:
  if not CLI_PYPROJECT.exists():
    return ""
  match = TOML_DECLARATION.search(CLI_PYPROJECT.read_text(encoding="utf-8"))
  return match.group(1) if match else ""


def sync_cli_init(version: str) -> bool:
  """Keep ``cli/paiku_cli/__init__.py`` synchronized with the canonical version."""
  if not CLI_INIT_PY.exists():
    return False
  text = CLI_INIT_PY.read_text(encoding="utf-8")
  updated, count = re.subn(r'(?m)^(VERSION\s*=\s*")([^"]+)(")', rf"\g<1>{version}\g<3>", text, count=1)
  if count == 0 or updated == text:
    return False
  CLI_INIT_PY.write_text(updated, encoding="utf-8")
  return True


def declared_cli_init() -> str:
  if not CLI_INIT_PY.exists():
    return ""
  match = PY_DECLARATION.search(CLI_INIT_PY.read_text(encoding="utf-8"))
  return match.group(1) if match else ""


def sync_package_json(version: str) -> bool:
  """Write *version* into ``package.json`` and mark the field generated.

  The rest of the file is left alone: it is hand-maintained, only the version is
  generated, and rewriting the whole document would turn every unrelated edit into
  a diff of this tool's.

  Args:
      version (str): The version to write.

  Returns:
      bool: True if the file changed.
  """
  if not PACKAGE_JSON.exists():
    fail(f"{PACKAGE_JSON.relative_to(REPO_ROOT)} not found; refusing to create it.")
  text = PACKAGE_JSON.read_text(encoding="utf-8")
  data = json.loads(text)
  if data.get("version") == version and data.get("//version") == PACKAGE_JSON_MARKER:
    return False
  # Any existing marker goes first. The insert below is not idempotent on its own: it adds
  # a line above `"version"` and does not look for one already there, so every bump after
  # the first left another copy behind. `json.loads` collapses a duplicate key silently --
  # last one wins -- so the file stayed valid and the check above kept passing. It had
  # already fired once: `package.json` carried two `"//version"` lines before this fix.
  text = re.sub(
    r'(?m)^[ \t]*"//version"[ \t]*:[ \t]*"[^"]*",[ \t]*\n',
    "",
    text,
  )
  updated, count = re.subn(
    r'("version"\s*:\s*")[^"]+(")',
    rf"\g<1>{version}\g<2>",
    text,
    count=1,
  )
  if count == 0:
    fail(f"Could not find a version field in {PACKAGE_JSON.relative_to(REPO_ROOT)}.")
  # The marker goes directly above the version it explains.
  updated = re.sub(
    r'(?m)^([ \t]*)("version"[ \t]*:[ \t]*"[^"]+",[ \t]*)$',
    lambda m: (
      f'{m.group(1)}"//version": {json.dumps(PACKAGE_JSON_MARKER)},\n{m.group(1)}{m.group(2)}'
    ),
    updated,
    count=1,
  )
  PACKAGE_JSON.write_text(updated, encoding="utf-8")
  return True


def declared_package_json() -> str:
  """Read the version ``package.json`` declares.

  Returns:
      str: The declared version, or an empty string if it cannot be read.
  """
  if not PACKAGE_JSON.exists():
    return ""
  try:
    return str(json.loads(PACKAGE_JSON.read_text(encoding="utf-8")).get("version", ""))
  except json.JSONDecodeError:
    return ""


def sync_package_lock(version: str) -> bool:
  """Write *version* into ``package-lock.json``.

  npm reads the lockfile's version for exactly the same purposes as the
  manifest's, so leaving it behind would put a second wrong number into the
  repository -- which is the state this tool exists to end.

  Args:
      version (str): The version to write.

  Returns:
      bool: True if the file changed, or the file does not exist.
  """
  if not PACKAGE_LOCK.exists():
    return False
  text = PACKAGE_LOCK.read_text(encoding="utf-8")
  data = json.loads(text)
  changed = data.get("version") != version
  data["version"] = version
  packages = data.get("packages")
  if isinstance(packages, dict) and "" in packages:
    changed = changed or packages[""].get("version") != version
    packages[""]["version"] = version
  if not changed:
    return False
  PACKAGE_LOCK.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
  return True


def declared_package_lock() -> str:
  """Read the version ``package-lock.json`` declares.

  Returns:
      str: The declared version, or an empty string if it cannot be read.
  """
  if not PACKAGE_LOCK.exists():
    return ""
  try:
    return str(json.loads(PACKAGE_LOCK.read_text(encoding="utf-8")).get("version", ""))
  except json.JSONDecodeError:
    return ""


def scaffold_changelog_section(version: str) -> bool:
  """Add an empty section for *version* at the top of the version list.

  The section is created empty on purpose. A version with no section fails the
  release gate, which makes the gate ask for something; a version with an empty
  section passes the same check while documenting nothing, which is worse than
  either.

  Args:
      version (str): The version being prepared.

  Returns:
      bool: True if the file changed.
  """
  if not CHANGELOG.exists():
    return False
  text = CHANGELOG.read_text(encoding="utf-8")
  heading = f"## [{version}]"
  if heading in text:
    return False
  section = (
    f"{heading} - UNRELEASED\n\n"
    "### Added\n\n"
    "### Changed\n\n"
    "### Fixed\n\n"
  )
  match = re.search(r"(?m)^## \[", text)
  if match:
    updated = text[: match.start()] + section + text[match.start() :]
  else:
    updated = text.rstrip("\n") + "\n\n" + section
  CHANGELOG.write_text(updated, encoding="utf-8")
  return True


def finalise_changelog_date(version: str) -> bool:
  """Replace ``UNRELEASED`` with today's date for *version*.

  Args:
      version (str): The version being released.

  Returns:
      bool: True if the file changed.
  """
  if not CHANGELOG.exists():
    return False
  text = CHANGELOG.read_text(encoding="utf-8")
  heading = f"## [{version}] - UNRELEASED"
  if heading not in text:
    return False
  CHANGELOG.write_text(
    text.replace(heading, f"## [{version}] - {date.today().isoformat()}", 1), encoding="utf-8"
  )
  return True


def tracked_files() -> list:
  """List the repository's tracked files plus its untracked, unignored ones.

  Untracked files are included because the interesting case is a file someone has
  just created: the check that refuses a second source of truth is worth least at
  the moment the second one appears, and `git ls-files` alone reports it only after
  it is staged.

  Returns:
      list: Paths relative to the repository root.
  """
  files = []
  for extra in ([], ["-o", "--exclude-standard"]):
    try:
      result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", *extra],
        capture_output=True,
        check=True,
      )
    except (subprocess.SubprocessError, FileNotFoundError):
      return [
        str(path.relative_to(REPO_ROOT))
        for path in REPO_ROOT.rglob("*")
        if path.is_file() and ".git" not in path.parts
      ]
    files.extend(f for f in result.stdout.decode("utf-8").split("\0") if f)
  return sorted(set(files))


def json_manifest_version(text: str) -> list:
  """Return the version a JSON *package manifest* declares.

  A JSON file counts as declaring a project version only when it is a package
  manifest: an object with both ``name`` and ``version``. `.vscode/launch.json`
  declares a ``"version"`` too, but that is the version of the editor's file
  format; failing a release over it would be a false refusal, and a gate that
  cries wolf is one people learn to run past.

  Args:
      text (str): The file's contents.

  Returns:
      list: The declared version, or an empty list if this is not a manifest.
  """
  try:
    data = json.loads(text)
  except json.JSONDecodeError:
    # JSON with comments: `.vscode` files. Not a manifest.
    return []
  if not isinstance(data, dict) or "name" not in data or "version" not in data:
    return []
  return [str(data["version"])]


def unmarked_declarations() -> list:
  """Find version declarations outside the canonical file and the generated ones.

  A second source of truth is the failure this whole tool exists to prevent, and
  it arrives by someone adding a file rather than by editing a generated one.

  Returns:
      list: ``(relative path, declared value)`` for each unmarked declaration.
  """
  canonical = read_canonical()
  # The canonical declaration, the generated files, and `paiku.toml` -- which is a
  # configuration file and not a version declaration site, so a `version = "..."` line in
  # it is somebody editing configuration rather than introducing a second version. It is
  # listed here rather than taught about separately, so that adding a configuration file
  # means adding a name here, which is a decision someone has to make.
  generated = {
    str(PYPROJECT.relative_to(REPO_ROOT)),
    str(VERSION_PY.relative_to(REPO_ROOT)),
    str(PACKAGE_JSON.relative_to(REPO_ROOT)),
    str(PACKAGE_LOCK.relative_to(REPO_ROOT)),
    str(CLI_PYPROJECT.relative_to(REPO_ROOT)),
    str(CLI_INIT_PY.relative_to(REPO_ROOT)),
    "paiku.toml",
  }
  found = []
  for relative in tracked_files():
    if relative in generated:
      continue
    path = Path(relative)
    if path.suffix not in SCANNED_SUFFIXES or any(part in SCANNED_SKIP_DIRS for part in path.parts):
      continue
    try:
      text = (REPO_ROOT / path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
      continue
    if path.suffix == ".json":
      values = json_manifest_version(text)
    else:
      values = [m.group(1) for m in DECLARATION_BY_SUFFIX.get(path.suffix, PY_DECLARATION).finditer(text)]
    for value in values:
      if value == canonical or value.startswith("$"):
        continue
      found.append((relative, value))
  return found


def check() -> bool:
  """Verify that every declaration agrees with the canonical version.

  Returns:
      bool: True when the project is consistent.
  """
  canonical = read_canonical()
  if not canonical:
    fail(f"{PYPROJECT.relative_to(REPO_ROOT)} declares no [project] version.")
  parse_semver(canonical)

  errors = []

  for path, reader in (
    (VERSION_PY, declared_version_py),
    (PACKAGE_JSON, declared_package_json),
    (PACKAGE_LOCK, declared_package_lock),
    (CLI_PYPROJECT, declared_cli_pyproject),
    (CLI_INIT_PY, declared_cli_init),
  ):
    relative = str(path.relative_to(REPO_ROOT))
    if not path.exists():
      errors.append(f"{relative} does not exist; run `python scripts/version.py sync`.")
      continue
    found = reader()
    if found != canonical:
      errors.append(f"{relative} has version '{found}', expected '{canonical}'.")

  # A generated file that has lost its marker is a file a reader will edit next.
  if VERSION_PY.exists() and GENERATED_MARKER not in VERSION_PY.read_text(encoding="utf-8"):
    errors.append(f"version.py is not marked '{GENERATED_MARKER}'; it looks hand-maintained.")
  if PACKAGE_JSON.exists():
    package_text = PACKAGE_JSON.read_text(encoding="utf-8")
    if '"//version"' not in package_text:
      errors.append("package.json has no '//version' marker saying the version is generated.")

  for relative, value in unmarked_declarations():
    errors.append(
      f"{relative} declares version '{value}' but is neither the canonical declaration "
      f"(pyproject.toml, '{canonical}') nor a marked generated file."
    )

  if errors:
    fail(f"Version declarations disagree; expected {canonical} everywhere.", *errors)

  print(f"OK: every version declaration is {canonical}.")
  return True


def sync(canonical: str) -> bool:
  """Bring every generated file into agreement with *canonical*.

  Args:
      canonical (str): The canonical version.

  Returns:
      bool: True if any file changed.
  """
  changed = False
  for path, writer in (
    (VERSION_PY, generate_version_py),
    (PACKAGE_JSON, sync_package_json),
    (PACKAGE_LOCK, sync_package_lock),
    (CLI_PYPROJECT, sync_cli_pyproject),
    (CLI_INIT_PY, sync_cli_init),
  ):
    relative = str(path.relative_to(REPO_ROOT))
    if writer(canonical):
      print(f"  updated {relative}")
      changed = True
    else:
      print(f"  unchanged {relative}")
  if scaffold_changelog_section(canonical):
    print(f"  updated {CHANGELOG.relative_to(REPO_ROOT)} (new section for {canonical})")
    changed = True
  return changed


def main() -> None:
  """Parse arguments and run the requested action."""
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument(
    "target",
    nargs="?",
    help="check (default) | show | sync, or an explicit X.Y.Z version to set",
  )
  parser.add_argument("--bump", choices=["major", "minor", "patch"], help="Increment a component")
  parser.add_argument(
    "--date",
    action="store_true",
    help="Replace UNRELEASED with today's date in the current version's section",
  )
  args = parser.parse_args()

  target = args.target
  if target and target not in COMMANDS and not SEMVER.match(target):
    fail(
      f"Unknown argument '{target}'.",
      "Use one of: " + ", ".join(sorted(COMMANDS)) + ", an explicit X.Y.Z version, or --bump.",
    )

  canonical = read_canonical()

  if target and SEMVER.match(target):
    proposed = target
    print(f"Current version: {canonical}")
    require_not_lower(canonical, proposed)
    if proposed == canonical:
      print(f"Version is already {proposed}; syncing generated files.")
    else:
      print(f"New version:     {proposed}")
      if write_canonical(proposed):
        print(f"  updated {PYPROJECT.relative_to(REPO_ROOT)}")
    sync(proposed)
    check()
    return

  if args.bump:
    proposed = bump(canonical, args.bump)
    print(f"Current version: {canonical}")
    print(f"New version:     {proposed}")
    if write_canonical(proposed):
      print(f"  updated {PYPROJECT.relative_to(REPO_ROOT)}")
    if args.date:
      finalise_changelog_date(proposed)
    sync(proposed)
    check()
    return

  if args.date:
    if finalise_changelog_date(canonical):
      print(f"  updated {CHANGELOG.relative_to(REPO_ROOT)} ({canonical} dated)")
    else:
      print(f"{canonical} is not marked UNRELEASED; nothing dated.")
    check()
    return

  if target == "show":
    print(canonical)
    return

  if target == "sync":
    sync(canonical)
    check()
    return

  check()


if __name__ == "__main__":
  main()
