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
"""Check that the release documentation still describes the tooling.

Documentation that names a file or a command that no longer exists is worse than
none, because it is believed. A reader who follows `python scripts/version.py
--bump releaes` finds an argparse error and concludes the tooling is broken, rather
than that the page is stale.

What is checked:
  1. the canonical declaration is named as the tool defines it, and the generated
     files are named as the tool generates them
  2. the generated marker the documentation quotes is the marker the generator writes
  3. every `python scripts/...` command in the documentation names a script that
     exists, and uses only flags and subcommands that script accepts
  4. every repository path the documentation tells a contributor to edit exists

Usage:
    python scripts/check_docs.py
    python scripts/check_docs.py --verbose
"""

import argparse
import ast
import importlib.util
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSION_TOOL = REPO_ROOT / "scripts" / "version.py"
DOCUMENTS = (
  REPO_ROOT / "docs" / "RELEASE_PROCESS.md",
  REPO_ROOT / "docs" / "CONTRIBUTING.md",
)

# Every Markdown file a reader might follow a link in, not only the two named above. A
# broken link in the README is the first thing a visitor meets, and a documentation index
# listing files that do not exist yet is worse than no index.
MARKDOWN = tuple(
  REPO_ROOT / name
  for name in ("README.md", "SECURITY.md", "LICENSING.md", "CHANGELOG.md", "docs/ROADMAP.md",
               "docs/ARCHITECTURE.md", "docs/INSTALL.md", "docs/DEPLOYMENT.md")
)

# `python scripts/version.py --bump minor`, in a fenced block or in prose. The argument
# list stops at anything that cannot be an argument -- a shell comment, a sentence --
# rather than swallowing the rest of the line.
COMMAND = re.compile(
  r"\bpython3?[ \t]+(scripts/[A-Za-z0-9_]+\.py)((?:[ \t]+[A-Za-z0-9_./+@-]+)*)"
)
FLAG_DECLARED = re.compile(r"""add_argument\(\s*["'](--[a-z0-9-]+)["']""")
CHOICES = re.compile(r"choices=\[([^\]]*)\]")
COMMANDS_SET = re.compile(r"^COMMANDS\s*=\s*\{(.*)\}\s*$", re.MULTILINE)
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def load_tool(path: Path):
  """Import the version tool as a module, without putting scripts/ on sys.path.

  Args:
      path (Path): The tool's path.

  Returns:
      module: The imported module.
  """
  spec = importlib.util.spec_from_file_location("paiku_version_tool", path)
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return module


def quoted(text: str) -> set:
  """Return the quoted strings in a fragment of source.

  Args:
      text (str): Source text.

  Returns:
      set: Every single- or double-quoted string literal found in it.
  """
  return {match.group(1) for match in re.finditer(r"""["']([^"']+)["']""", text)}


def accepted_arguments(source: str) -> tuple:
  """Read what a script accepts, from its argparse definition.

  Read from the source rather than by running `--help`, so the check does not depend
  on the interpreter's own output format staying stable.

  Args:
      source (str): The script's source.

  Returns:
      tuple: ``(flags, choices)``.
  """
  flags = {match.group(1) for match in FLAG_DECLARED.finditer(source)}
  flags.add("--help")
  options = set()
  for group in CHOICES.findall(source):
    options |= quoted(group)
  for group in COMMANDS_SET.findall(source):
    try:
      options |= set(ast.literal_eval("{" + group + "}"))
    except (SyntaxError, ValueError):
      options |= quoted(group)
  return flags, options


def main() -> None:
  """Parse arguments and run every check."""
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument("--verbose", action="store_true", help="Print every finding, not just errors")
  args = parser.parse_args()

  tool = load_tool(VERSION_TOOL)
  release_doc = DOCUMENTS[0]
  text = release_doc.read_text(encoding="utf-8") if release_doc.exists() else ""

  errors = []

  if not text:
    errors.append(f"{release_doc.relative_to(REPO_ROOT)} not found; nothing to check.")

  # 1. The canonical declaration, as the tool defines it rather than as prose describes it.
  canonical_file = tool.PYPROJECT.relative_to(REPO_ROOT)
  if canonical_file.name not in text:
    errors.append(f"{release_doc.name} does not name {canonical_file} as the version declaration.")
  if "[project] version" not in text:
    errors.append(
      f"{release_doc.name} does not say where in {canonical_file.name} the version lives: "
      "expected `[project] version`."
    )
  if not re.search(rf"`{re.escape(canonical_file.name)}`[^\n]*\bis the canonical\b", text):
    errors.append(
      f"{release_doc.name} does not say that {canonical_file.name} is the canonical declaration."
    )

  # 2. The generated files, the marker that says they are generated, and a guarantee that
  # none of them is described as canonical -- the one claim that would send a contributor
  # to edit a file whose edits are refused.
  for path in (tool.VERSION_PY, tool.PACKAGE_JSON, tool.PACKAGE_LOCK):
    if path.name not in text:
      errors.append(f"{release_doc.name} does not mention {path.name}, which the tool generates.")
    if re.search(rf"`{re.escape(path.name)}`[^\n]*\b(?:is|as) canonical\b", text):
      errors.append(
        f"{release_doc.name} describes {path.name} as canonical, but the tool generates it "
        f"from {canonical_file.name} and refuses edits to it."
      )
  if tool.GENERATED_MARKER not in text:
    errors.append(
      f"{release_doc.name} does not quote the generator's marker "
      f"('{tool.GENERATED_MARKER}'), so a reader cannot tell a generated file from a hand-written one."
    )
  if "Do not edit" not in text:
    errors.append(f"{release_doc.name} does not tell the reader that generated files must not be edited.")

  # 3. The configuration surface, as the code declares it rather than as prose describes it.
  #    A reader who follows a file name that no longer exists acts on it, so the names in
  #    the documentation are checked against the files and keys that actually exist.
  config_file = REPO_ROOT / "paiku.toml"
  env_example = REPO_ROOT / ".env.example"
  release_text = release_doc.read_text(encoding="utf-8") if release_doc.exists() else ""

  if not config_file.exists():
    errors.append(f"{release_doc.name} documents configuration but {config_file.name} does not exist.")
  elif config_file.name not in release_text:
    errors.append(
      f"{release_doc.name} does not name {config_file.name}, which declares every non-credential setting."
    )

  if not env_example.exists():
    errors.append(f"{release_doc.name} documents credentials but {env_example.name} does not exist.")
  else:
    documented_env = {
      match.group(1)
      for match in re.finditer(r"^([A-Z_][A-Z0-9_]*)=", env_example.read_text(encoding="utf-8"), re.MULTILINE)
    }
    config_source = REPO_ROOT / "app" / "config.py"
    if config_source.exists():
      source = config_source.read_text(encoding="utf-8")
      required_block = re.search(r"REQUIRED_CREDENTIALS\s*=\s*\((.*?)\n\)", source, re.DOTALL)
      read_credentials = set(re.findall(r'\(\s*"([A-Z_][A-Z0-9_]*)"\s*,', required_block.group(1))) if required_block else set()
      read_credentials |= set(re.findall(r'take\("([A-Z_][A-Z0-9_]*)"\)', source))
      for name in sorted(read_credentials):
        # Only credentials need documenting; a non-credential key read by name is a setting
        # and belongs in paiku.toml, which `scripts/check_config.py` covers.
        if not any(word in name for word in ("SECRET", "SALT", "PASSWORD", "TOKEN", "DB_URL", "MAIL_")):
          continue
        if name not in documented_env:
          errors.append(
            f"{name} is read by app/config.py but is not in {env_example.name} and is named nowhere "
            f"in {release_doc.name}."
          )
        if name not in release_text:
          errors.append(
            f"{release_doc.name} does not list the credential {name}, so a deployment reading it cannot "
            f"know to supply one."
          )

  # 3. Every documented command: the script exists, and its flags and subcommands are real.
  sources = {}
  for document in DOCUMENTS:
    if not document.exists():
      continue
    for match in COMMAND.finditer(document.read_text(encoding="utf-8")):
      script = REPO_ROOT / match.group(1)
      if not script.exists():
        errors.append(
          f"{document.name} documents `{script.relative_to(REPO_ROOT)}`, which does not exist."
        )
        continue
      if script not in sources:
        sources[script] = accepted_arguments(script.read_text(encoding="utf-8"))
      flags, options = sources[script]
      for token in match.group(2).split():
        documented = f"python {match.group(1)} {token}"
        if token.startswith("-"):
          if token not in flags:
            errors.append(f"{document.name} documents `{documented}`, which {script.name} does not accept.")
        elif SEMVER.match(token) or token in options:
          continue
        elif (REPO_ROOT / token).exists():
          continue
        else:
          errors.append(
            f"{document.name} documents `{documented}`, where `{token}` is neither a version, "
            f"a subcommand {script.name} accepts, nor a path that exists."
          )

  # 5. Every repository-relative path the documentation links to exists.
  #
  #    A link is a promise. `docs/ARCHITECTURE.md` in a table of contents is a promise that
  #    the file is written, and it is only true because §5 writes it -- which nothing
  #    enforced until this check. Verified by adding a link to a file that does not exist.
  link = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s]+)(?:\s+\"[^\"]*\")?\)")
  checked_links = 0
  for document in MARKDOWN:
    if not document.exists():
      continue
    text = document.read_text(encoding="utf-8")
    for match in link.finditer(text):
      target = match.group(1).split("#", 1)[0]
      if not target:
        continue
      checked_links += 1
      # Resolve relative to the document, because a link inside docs/ is written that way
      # and is correct there. Falling back to the repository root catches `CHANGELOG.md`
      # written from docs/ as well, which is the same link with a different base.
      candidates = ((document.parent / target), (REPO_ROOT / target))
      if not any(candidate.exists() for candidate in candidates):
        errors.append(
          f"{document.relative_to(REPO_ROOT)} links to {target}, which does not exist."
        )

  if errors:
    print(f"FAIL: the documentation does not match the tooling ({len(errors)} problems):", file=sys.stderr)
    for error in errors:
      print(f"  {error}", file=sys.stderr)
    sys.exit(1)

  print(
    f"OK: {release_doc.name} names the canonical file and only real tool commands; "
    f"{checked_links} documentation link(s) resolve."
  )
  if args.verbose:
    for document in DOCUMENTS:
      print(f"  checked {document.relative_to(REPO_ROOT)}")
    for script in sorted(sources):
      print(f"  checked commands for {script.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
  main()
