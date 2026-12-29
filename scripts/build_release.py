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
"""Build the release artefact and verify it contains what the application needs.

This replaces `tools/build.sh`, which used `sed -i ''` -- BSD syntax that fails on
GNU/Linux, the platform this project is deployed on -- wrote into a `.build/`
directory it never created, and tarred a file list whose contents nobody had
checked. A release artefact that cannot boot is discovered by the person deploying
it, which is the worst place and the latest moment to discover it.

It is a Python script rather than a shell script for the same reason: portable
syntax is syntax that is one language on every platform.

Usage:
    python scripts/build_release.py                  # build and verify
    python scripts/build_release.py --output dist
    python scripts/build_release.py --root ../copy  # build from another tree
    python scripts/build_release.py --verify dist/paiku-0.10.0.tar.gz

Exits non-zero when a required file is missing, naming every absent one: a check
that reports the first missing file turns a three-file mistake into three runs.
"""

import argparse
import sys
import tarfile
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = "dist"

# What goes in. Directories are included whole; the exclusions below are applied to
# their contents.
INCLUDE = (
    ".env.example",
    "app",
    "costs",
    "migrations",
    "setup",
    "src/sql",
    "setup/db",
    "CHANGELOG.md",
    "README.md",
    "install.sh",
    "ingest_measures.sh",
    # The application's configuration. `paiku.toml` is committed and declares every
    # non-credential setting; `.env.example` documents the credentials, which are in a
    # gitignored `.env` that never travels with a release.
    "paiku.toml",
    "paiku-cli.sh",
    "paiku.ini",
    # The packaging metadata travels with the artefact: it declares the version and the
    # licence the release is published under, and a deployment that installs the tree
    # rather than copying it needs it.
    "pyproject.toml",
    "requirements.txt",
    "revision.py",
    "sync.sh",
    "version.py",
    "wsgi.py",
)

# Secrets and per-machine configuration are in the working tree, never in the artefact.
# `.env` holds the six credentials -- the database password, the cookie-signing key, the
# token salt, the SMTP password -- so it is excluded by name and not by suffix, because a
# rule that catches every `.env*` would also catch `.env.example`, which the artefact must
# carry. That is the same mistake the repository's own `.gitignore` was making until
# 0.13.0 added `!.env.example` to it.
EXCLUDE_NAMES = {
    ".git",
    ".DS_Store",
    "__pycache__",
    # `.env` and the two generated configuration files are named, not matched by
    # pattern: a rule that catches every `.env*` also catches `.env.example`, which the
    # artefact must carry.
    ".env",
    "node_modules",
}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".log", ".sqlite"}

# What the application cannot run without. Grouped by what breaks when it is absent,
# so a failure says which kind of file is missing rather than only which path.
REQUIRED = {
  "the application package": (
    "app/__init__.py",
    "app/fn.py",
  ),
  "the page templates": (
    "app/templates/index.html",
    "app/templates/_i/base.html",
    "app/templates/_i/common.html",
  ),
  "the static assets": (
    "app/static/style/paiku.css",
    "app/static/script/paiku.js",
    "app/static/img/paiku-logo-title-300-blue.png",
  ),
  "the server configuration": (
    "paiku.ini",
    "wsgi.py",
  ),
  # The application cannot start without these two, so an artefact without them is
  # refused rather than shipped. `paiku.toml` declares every non-credential setting and
  # `.env.example` documents the credentials; `.env` itself is never in the artefact,
  # because it is the deployment's and not the release's.
  "its configuration": (
    "paiku.toml",
    ".env.example",
  ),
  "the database objects": (
    "migrations/env.py",
    "migrations/versions",
    "setup/db/mk.users.sql",
    "setup/db/views",
    "setup/db/functions",
    "src/sql/paiku-stats.sql",
  ),
  "the query files the application reads": (
    "app/resources/sql",
  ),
  "the tariff seed dataset": (
    "costs/tariffs_seed.json",
  ),
  "the version and its dependency list": (
    "version.py",
    "revision.py",
    "requirements.txt",
  ),
  # `scripts/version.py` reads this to find the canonical version, and the release
  # workflow runs that script against the artefact it just built -- so an artefact
  # without it cannot be verified, and shipping one that cannot be verified ships a
  # release nobody can check the version of.
  "the canonical version declaration": (
    "pyproject.toml",
  ),
}


def read_version(root: Path) -> str:
  """Read the canonical version from a source tree.

  Args:
      root (Path): The tree to read.

  Returns:
      str: The declared version.

  Raises:
      SystemExit: If it cannot be read.
  """
  try:
    with open(root / "pyproject.toml", "rb") as fh:
      version = str(tomllib.load(fh).get("project", {}).get("version", ""))
  except (FileNotFoundError, tomllib.TOMLDecodeError):
    version = ""
  if not version:
    print("FAIL: no canonical version in pyproject.toml [project].", file=sys.stderr)
    sys.exit(1)
  return version


def is_excluded(relative: Path) -> bool:
  """Say whether a path is excluded from the artefact.

  Args:
      relative (Path): The path, relative to the source tree.

  Returns:
      bool: True when the path must not be packaged.
  """
  if relative in (Path("config.py"), Path("params.py")):
    return True
  if relative.name in EXCLUDE_NAMES or relative.suffix in EXCLUDE_SUFFIXES:
    return True
  return any(part in EXCLUDE_NAMES for part in relative.parts)


def collect(root: Path) -> list:
  """List the files that go into the artefact, in a stable order.

  A reproducible order is not a nicety: it is what makes two builds of one commit
  produce the same bytes, which is what lets anyone else confirm what was deployed.

  Args:
      root (Path): The source tree.

  Returns:
      list: ``(absolute path, path relative to the tree)`` pairs.
  """
  files = []
  for entry in INCLUDE:
    source = root / entry
    if source.is_dir():
      files.extend(
        sorted(p for p in source.rglob("*") if p.is_file())
      )
    elif source.is_file():
      files.append(source)
  kept = []
  for path in files:
    relative = path.relative_to(root)
    if is_excluded(relative):
      continue
    kept.append((path, relative))
  return sorted(kept, key=lambda pair: str(pair[1]))


def verify(entries: list, version: str) -> None:
  """Refuse an artefact that is missing a required file.

  A requirement naming a directory is satisfied by that directory or by anything
  inside it: this script packages files only, so a directory has no entry of its
  own in the archive, and requiring one would make the check depend on how the
  archive was written rather than on what it contains.

  Args:
      entries (list): The packaged paths, relative to the artefact root.
      version (str): The version being built, for the message.

  Raises:
      SystemExit: Naming every required file that is absent.
  """
  present = {str(entry) for entry in entries}

  def satisfied(name: str) -> bool:
    """Say whether a required path is in the artefact.

    Args:
        name (str): The required path.

    Returns:
        bool: True when it, or something inside it, is packaged.
    """
    return name in present or any(entry.startswith(f"{name}/") for entry in present)

  missing = []
  for group, required in REQUIRED.items():
    for name in required:
      if not satisfied(name):
        missing.append(f"  {name}  ({group})")

  if missing:
    print(f"FAIL: the {version} artefact is missing {len(missing)} required entries:", file=sys.stderr)
    for line in missing:
      print(line, file=sys.stderr)
    print(
      "\nThe artefact is not published. Fix what is missing and build again;",
      "an artefact that cannot boot is found by whoever deploys it.",
      file=sys.stderr,
    )
    sys.exit(1)

  print(
    f"OK: the artefact contains all {sum(len(v) for v in REQUIRED.values())} required entries.",
    flush=True,
  )


def build(root: Path, output: Path) -> Path:
  """Build the artefact and verify it.

  Args:
      root (Path): The source tree.
      output (Path): The directory to write into.

  Returns:
      Path: The archive written.
  """
  version = read_version(root)
  files = collect(root)
  verify([relative for _, relative in files], version)

  output.mkdir(parents=True, exist_ok=True)
  archive = output / f"paiku-{version}.tar.gz"

  # A fixed mtime, uid and gid, because the point of an artefact you can verify is
  # that two people building it get the same bytes.
  epoch = 0
  with tarfile.open(archive, "w:gz", format=tarfile.GNU_FORMAT) as tar:
    for path, relative in files:
      info = tar.gettarinfo(str(path), arcname=str(relative))
      info.mtime = epoch
      info.uid = info.gid = 0
      info.uname = info.gname = ""
      with open(path, "rb") as fh:
        tar.addfile(info, fh)

  print(
    f"Built {archive} ({archive.stat().st_size} bytes, {len(files)} files, version {version}).",
    flush=True,
  )
  verify_archive(archive, version)
  return archive


def verify_archive(archive: Path, version: str) -> None:
  """Verify an existing archive by listing what it actually contains.

  The verification above reads the source tree, so it proves the file list was
  right. This reads the archive, so it proves the archive is what was written --
  which is the one that ships.

  Args:
      archive (Path): The archive to inspect.
      version (str): The version expected inside it.

  Raises:
      SystemExit: If the archive cannot be read or is missing a required entry.
  """
  try:
    with tarfile.open(archive, "r:gz") as tar:
      names = [name for name in tar.getnames() if not name.endswith("/")]
  except tarfile.TarError as error:
    print(f"FAIL: cannot read {archive}: {error}", file=sys.stderr)
    sys.exit(1)
  verify(names, version)


def main() -> None:
  """Parse arguments, then build or verify."""
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument(
    "--root", default=str(REPO_ROOT), help="Source tree to package (default: this repository)"
  )
  parser.add_argument(
    "--output", default=None, help=f"Directory for the archive (default: <root>/{DEFAULT_OUTPUT})"
  )
  parser.add_argument("--verify", metavar="ARCHIVE", help="Verify an existing archive instead")
  args = parser.parse_args()

  if args.verify:
    archive = Path(args.verify)
    verify_archive(archive, read_version(Path(args.root)))
    return

  root = Path(args.root).resolve()
  output = Path(args.output).resolve() if args.output else root / DEFAULT_OUTPUT
  build(root, output)


if __name__ == "__main__":
  main()
