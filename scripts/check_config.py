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
"""Check that configuration is declared once, read somewhere, and never committed.

Three failures, all of the same shape -- a second source of truth, or a dead one:

  1. a key declared in `paiku.toml` that nothing reads
  2. a credential written in `paiku.toml`
  3. a credential the application reads that `.env.example` does not document

A check that only fires in production is a check that gets disabled, so this runs in
CI on every branch.

Usage:
    python scripts/check_config.py
    python scripts/check_config.py --verbose

Exit codes: 0 all three hold, 1 at least one does not.
"""

import argparse
import ast
import re
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CONFIG_FILE = REPO_ROOT / "paiku.toml"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
CONFIG_MODULE = REPO_ROOT / "app" / "config.py"

# Settings with no reader anywhere in this repository, because a library reads them
# by convention rather than by name. Flask reads SECRET_KEY, SESSION_*,
# PERMANENT_SESSION_LIFETIME and SQLALCHEMY_*; Flask-Mail reads MAIL_*;
# Flask-SQLAlchemy reads SQLALCHEMY_*.
#
# This list is a liability and it is deliberate: the alternative is a check that
# silently ignores keys it cannot see a reader for, and a check that lies about
# its own coverage is worse than no check. A key belongs here only when a named
# extension consumes it -- not because a reader could not be found.
CONVENTION_CONSUMED = frozenset({
  # Flask & Flask-WTF / Flask-Limiter
  "SECRET_KEY",
  "SESSION_TYPE",
  "SESSION_COOKIE_NAME",
  "SESSION_COOKIE_SECURE",
  "SESSION_COOKIE_HTTPONLY",
  "SESSION_COOKIE_SAMESITE",
  "PERMANENT_SESSION_LIFETIME",
  "WTF_CSRF_TIME_LIMIT",
  "RATELIMIT_ENABLED",
  "RATELIMIT_DEFAULT",
  "SQLALCHEMY_DATABASE_URI",
  "SQLALCHEMY_TRACK_MODIFICATIONS",
  "SQLALCHEMY_POOL_RECYCLE",
  "SQLALCHEMY_POOL_TIMEOUT",
  "SQLALCHEMY_PRE_PING",
  # Flask-Mail
  "MAIL_SERVER",
  "MAIL_PORT",
  "MAIL_USE_SSL",
  "MAIL_USE_TLS",
  "MAIL_USERNAME",
  "MAIL_PASSWORD",
  "MAIL_DEFAULT_SENDER",
})

READER_PENDING: dict[str, str] = {}

# Set by this change rather than by deployment-configuration: these are read from templates
# now, so the readers are `config.X` in Jinja rather than `CONFIG.X` in Python. Listed with
# the reason a textual scan cannot see them, because the scan looks for the attribute name
# in application code and `config.OPERATOR_NAME` only appears in a template.
TEMPLATE_READ = frozenset({
  "OPERATOR_NAME",             # terms_and_conditions.html, profile/register.html
  "OPERATOR_CONTACT_EMAIL",   # terms_and_conditions.html
  "OPERATOR_GOVERNING_LAW",   # terms_and_conditions.html
  "SOURCE_URL",               # terms_and_conditions.html, _i/footer.html
})

# Words that make a key a credential wherever it appears. Used for `paiku.toml`
# rather than a list of exact names, because the failure this catches is someone
# adding `smtp_password = "hunter2"` to the committed file -- a name nobody has
# seen before, which an exact list would not match.
CREDENTIAL_WORDS = ("SECRET", "PASSWORD", "PASSWD", "SALT", "TOKEN", "APIKEY", "API_KEY",
                    "PRIVATE", "CREDENTIAL", "AUTH")

# Public HTTPS endpoint URLs whose names incidentally contain "TOKEN" or "AUTH".
NON_CREDENTIAL_URLS = frozenset({
  "ingest.solaredge_token_url",
  "ingest.solaredge_authorize_url",
})

# Where a credential is allowed to appear, and whether it must.
CREDENTIAL_SOURCES = {
  "PAIKU_SECRET_KEY": True,
  "PAIKU_SECURITY_PASSWORD_SALT": True,
  "PAIKU_DB_URL": True,
  "PAIKU_POSTGRES_PASSWORD": True,
  "MAIL_USERNAME": False,
  "MAIL_PASSWORD": False,
  "PAIKU_SOLAREDGE_CLIENT_ID": False,
  "PAIKU_SOLAREDGE_CLIENT_SECRET": False,
  "OPENOBSERVE_ROOT_USER": False,
  "OPENOBSERVE_ROOT_PASSWORD": False,
  "OPENOBSERVE_BASIC_AUTH": False,
}

# Read from the config module rather than hard-coded, so adding a credential there
# without documenting it is caught rather than requiring an edit to this file.
REQUIRED_CREDENTIALS_PATTERN = re.compile(
  r"REQUIRED_CREDENTIALS\s*=\s*\((.*?)\n\)", re.DOTALL
)
CREDENTIAL_PAIR = re.compile(r'\(\s*"([A-Z_][A-Z0-9_]*)"\s*,')


def looks_like_credential(key: str) -> bool:
  """Say whether a key names a credential.

  Args:
      key (str): The key's name, without its table.

  Returns:
      bool: True when the name suggests a secret.
  """
  upper = key.upper()
  return any(word in upper for word in CREDENTIAL_WORDS)


def read_config_keys(path: Path) -> dict:
  """Read `paiku.toml` and flatten it to dotted keys.

  Args:
      path (Path): The file to read.

  Returns:
      dict: Dotted key to value.

  Raises:
      SystemExit: If the file is missing or is not valid TOML.
  """
  if not path.exists():
    print(f"FAIL: {path.relative_to(REPO_ROOT)} not found.", file=sys.stderr)
    print(
      "It declares every setting that is not a credential. Without it the application\n"
      "refuses to start, and a release built without it is an artefact that cannot run.",
      file=sys.stderr,
    )
    sys.exit(1)
  try:
    with open(path, "rb") as handle:
      parsed = tomllib.load(handle)
  except tomllib.TOMLDecodeError as error:
    print(f"FAIL: {path.relative_to(REPO_ROOT)} is not valid TOML: {error}", file=sys.stderr)
    sys.exit(1)

  flat = {}
  for table, value in parsed.items():
    if isinstance(value, dict):
      for key, nested in value.items():
        flat[f"{table}.{key}"] = nested
    else:
      flat[table] = value
  return flat


def readers_in(source: str) -> set:
  """Find every configuration name a Python source file mentions.

  Searches for `NAME`, `name` and `table.name` so that a setting consumed as a
  string -- `app.config['SECRET_KEY']`, `CONFIG.MAIL_PORT` -- is found as
  readily as one consumed as an attribute.

  Args:
      source (str): The file's contents.

  Returns:
      set: Every name it mentions, upper-cased.
  """
  found = set()
  for match in re.finditer(r"[A-Za-z_][A-Za-z0-9_.]*", source):
    token = match.group(0).upper()
    found.add(token)
    if "." in token:
      found.add(token.rsplit(".", 1)[1])
      found.add(token.replace(".", "_"))
  return found


def config_module_consumers() -> set:
  """Find every setting name the application mentions outside `app/config.py`.

  Args:
      None.

  Returns:
      set: Upper-cased names mentioned by application code and templates.
  """
  mentioned = set()
  roots = [REPO_ROOT / "app", REPO_ROOT / "wsgi.py", REPO_ROOT / "scripts"]
  suffixes = {".py", ".html"}
  # This file is excluded because it names every setting it knows about -- in
  # CONVENTION_CONSUMED, in READER_PENDING, and in its own comments. Counting those
  # as readers would make the check report every key as read, which is the failure
  # mode a self-referential check cannot detect in itself.
  skip = {CONFIG_MODULE, Path(__file__).resolve()}
  for root in roots:
    paths = root.rglob("*") if root.is_dir() else [root]
    for path in paths:
      if not path.is_file() or path.suffix not in suffixes:
        continue
      if path.resolve() in skip or "__pycache__" in path.parts:
        continue
      try:
        mentioned |= readers_in(path.read_text(encoding="utf-8"))
      except (UnicodeDecodeError, OSError):
        continue
  return mentioned


def settings_declared_in_module() -> dict:
  """Read the attribute names `app/config.py` declares.

  Parsed from the source rather than imported: importing it resolves the
  configuration, which raises when there is no `.env`, and this check has to run
  on a machine that has never deployed paiku.

  Args:
      None.

  Returns:
      dict: Attribute name to whether it has a default in the class body.

  Raises:
      SystemExit: If the module cannot be parsed.
  """
  if not CONFIG_MODULE.exists():
    print(f"FAIL: {CONFIG_MODULE.relative_to(REPO_ROOT)} not found.", file=sys.stderr)
    sys.exit(1)
  try:
    tree = ast.parse(CONFIG_MODULE.read_text(encoding="utf-8"))
  except SyntaxError as error:
    print(f"FAIL: {CONFIG_MODULE.relative_to(REPO_ROOT)} does not parse: {error}", file=sys.stderr)
    sys.exit(1)

  declared = {}
  for node in ast.walk(tree):
    if not isinstance(node, ast.ClassDef) or node.name != "Config":
      continue
    for item in node.body:
      if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
        declared[item.target.id] = item.value is not None
      elif isinstance(item, ast.Assign):
        for target in item.targets:
          if isinstance(target, ast.Name) and target.id.isupper():
            declared[target.id] = item.value is not None
  return declared


def settings_table() -> dict:
  """Read the `(attribute, toml key, cast)` table out of `app/config.py`.

  Parsed from the AST rather than imported, because importing resolves the
  configuration and that raises on a machine with no `.env`. The cast functions
  are `Name` nodes, so `ast.literal_eval` cannot read the whole tuple; the
  attribute and key are read per element instead.

  Reading this table rather than hard-coding the mapping here is the point: the
  module that does the reading is the module that declares what it reads, so the
  two cannot disagree about which key feeds which attribute.

  Returns:
      dict: `paiku.toml` key to the attribute that consumes it.
  """
  tree = ast.parse(CONFIG_MODULE.read_text(encoding="utf-8"))
  mapping = {}
  for node in ast.walk(tree):
    if not isinstance(node, ast.Assign):
      continue
    if not any(isinstance(t, ast.Name) and t.id == "settings" for t in node.targets):
      continue
    if not isinstance(node.value, (ast.Tuple, ast.List)):
      continue
    for element in node.value.elts:
      if not isinstance(element, ast.Tuple) or len(element.elts) < 2:
        continue
      attribute = element.elts[0]
      key = element.elts[1]
      if isinstance(attribute, ast.Constant) and isinstance(key, ast.Constant) and key.value:
        mapping[key.value] = attribute.value
  return mapping


def main() -> None:
  """Parse arguments and run all three checks."""
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument(
    "--verbose", action="store_true", help="List the keys each check accepted, not just failures"
  )
  args = parser.parse_args()

  declared = read_config_keys(CONFIG_FILE)
  settings_declared_in_module()
  consumers = config_module_consumers()
  errors = []

  # -- 1. a key declared and read nowhere ------------------------------------
  key_to_attribute = settings_table()
  if not key_to_attribute:
    print(
      f"FAIL: could not read the settings table out of {CONFIG_MODULE.relative_to(REPO_ROOT)}.",
      file=sys.stderr,
    )
    print(
      "That table is where each paiku.toml key is paired with the attribute that reads\n"
      "it. Without it this check cannot tell an unused key from a used one, and a check\n"
      "that cannot tell would report every key as unused -- or, worse, report none.",
      file=sys.stderr,
    )
    sys.exit(1)

  unread = []
  pending = []
  for key in sorted(declared):
    attribute = key_to_attribute.get(key)
    leaf = key.rsplit(".", 1)[-1].upper()
    if attribute is None:
      # Not in the table: either it is set from an attribute of the same name, or
      # nothing declares it. Both are worth a human look.
      unread.append(f"{key}  (no consumer declared in app/config.py)")
      continue
    # Checked before the reader search, not after: a setting whose reader is a
    # pending change is reported as pending even if something else happens to
    # mention the name, so the exemption cannot be satisfied by a comment.
    if attribute in READER_PENDING:
      pending.append(f"{key}  ({attribute}, read by {READER_PENDING[attribute]}, not yet applied)")
      continue
    if attribute in CONVENTION_CONSUMED or attribute in consumers or attribute.upper() in consumers:
      continue
    if leaf in consumers or leaf.replace("_", ".") in consumers:
      continue
    unread.append(f"{key}  ({attribute}, read nowhere)")

  for entry in unread:
    errors.append(f"{CONFIG_FILE.name} declares {entry}")

  # -- 2. a credential in the committed file --------------------------------
  for key, value in sorted(declared.items()):
    if key in NON_CREDENTIAL_URLS and str(value).startswith("https://"):
      continue
    leaf = key.rsplit(".", 1)[-1]
    if not (looks_like_credential(leaf) or leaf.upper() in CREDENTIAL_SOURCES):
      continue
    # `MAIL_USERNAME` is a credential by name but holds an address, not a secret,
    # and it is declared here only as the default sender's domain sibling. Any
    # non-empty value that is not an obvious placeholder is a leak.
    text = str(value).strip().lower()
    if text in ("", "changeme", "change_me", "todo", "none", "xxx", "xxxxxxx"):
      continue
    errors.append(
      f"{CONFIG_FILE.name} declares credential-shaped key {key} = {value!r}.\n"
      f"    Credentials belong in .env, never in a committed file. Add it to\n"
      f"    .env.example and read it from the environment."
    )

  # -- 3. a credential missing from .env.example -----------------------------
  if not ENV_EXAMPLE.exists():
    errors.append(f"{ENV_EXAMPLE.name} not found; every credential must be documented somewhere.")
    documented = set()
  else:
    documented = {
      match.group(1)
      for match in re.finditer(r"^([A-Z_][A-Z0-9_]*)=", ENV_EXAMPLE.read_text(encoding="utf-8"), re.MULTILINE)
    }

  module_source = CONFIG_MODULE.read_text(encoding="utf-8")
  block = REQUIRED_CREDENTIALS_PATTERN.search(module_source)
  required = set(CREDENTIAL_PAIR.findall(block.group(1))) if block else set()
  required |= {name for name in CREDENTIAL_SOURCES if CREDENTIAL_SOURCES[name]}
  required |= {name for name in CREDENTIAL_SOURCES if not CREDENTIAL_SOURCES[name]}

  for name in sorted(required):
    if name not in documented:
      errors.append(
        f"{name} is read by {CONFIG_MODULE.relative_to(REPO_ROOT)} but is not in {ENV_EXAMPLE.name}.\n"
        f"    A credential nobody can discover is a credential the next deployment\n"
        f"    invents differently."
      )

  # -- report ----------------------------------------------------------------
  if errors:
    print(f"FAIL: {len(errors)} configuration problem(s):", file=sys.stderr)
    for error in errors:
      print(f"  {error}", file=sys.stderr)
    sys.exit(1)

  print(
    f"OK: {len(declared)} settings declared in {CONFIG_FILE.name}, all read somewhere; "
    f"no credential in it; {len(required)} credentials documented in {ENV_EXAMPLE.name}."
  )
  for entry in pending:
    print(f"  declared, reader pending: {entry}")
  if args.verbose:
    for key in sorted(declared):
      print(f"  {key} -> {key_to_attribute.get(key, '(no consumer)')}")
    for name in sorted(required):
      print(f"  credential {name} documented in {ENV_EXAMPLE.name}")


if __name__ == "__main__":
  main()
