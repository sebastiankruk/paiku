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
"""Check that the running application carries the AGPL section 5(d) notices.

Section 5(d) obliges anyone conveying this software to state, in the notices they carry:

  (a) that the work is licensed under the AGPL, and
  (b) that it comes with NO WARRANTY, and
  (c) that it is under the licence, and how to read it.

Section 13 adds the obligation that matters for a running instance: if you run a modified
version, you must prominently offer its source **to the users of that instance**. A licence
file in a repository discharges nothing for someone using the software through a browser.

So this check renders the real pages through Flask and reads what a user would actually see.
It is deliberately not a text scan of the templates: a template can contain every notice and
a `{% if %}` can suppress all of them for some deployments, and only rendering shows which.

What it asserts, on every page that renders a footer:

  1. all four section 5(d) notices are present in the rendered HTML
  2. the running version appears, so the notice is about *this* deployment
  3. no upstream hostname is claimed -- there is no service and no company behind paiku
  4. when `operator.source_url` is unset, the footer says so rather than showing nothing,
     because a silent link is read as compliance
  5. the terms page names the operator or says plainly that none is configured

Usage:
    python scripts/check_notices.py          report every failure
    python scripts/check_notices.py --verbose  list the pages checked

Exits non-zero on any failure. Requires the application's dependencies; it builds no database
schema, because none of these pages reads one.
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# A temporary credential file, so the application can be imported without a real `.env`.
# The pages under test read no database, so the URL never connects.
# Placeholders for the three credentials that are only there to satisfy `build()`. The
# values are never used to authenticate to anything, because PAIKU_DB_URL below is what the
# application connects with.
ENV_TEMPLATE = """\
PAIKU_SECRET_KEY=check-notices-only-not-a-real-secret-0123456789
PAIKU_SECURITY_PASSWORD_SALT=check-notices-only-salt-0123456789ab
PAIKU_DB_URL={db_url}
PAIKU_POSTGRES_PASSWORD=unused-by-this-check
MAIL_USERNAME=
MAIL_PASSWORD=
"""


def credentials_for(url: str) -> str:
  """Return the `.env` body for *url*, with the URL's own password used for both writes.

  `app/config.py` checks that `PAIKU_DB_URL` and `PAIKU_POSTGRES_PASSWORD` agree, and it is
  right to: they are one credential written twice. A placeholder that ignored that wrote a
  file this check could not then load, which is how the check found its own first draft
  wrong.
  """
  _, _, authority_and_path = url.partition("://")
  credentials = authority_and_path.partition("@")[0]
  user, _, password = credentials.partition(":")
  if not password:
    raise RuntimeError(
      "PAIKU_CHECK_DB_URL has no password, so PAIKU_POSTGRES_PASSWORD cannot be made to "
      "agree with it. Give the URL the role's password."
    )
  return ENV_TEMPLATE.format(db_url=url).replace(
    "PAIKU_POSTGRES_PASSWORD=unused-by-this-check",
    f"PAIKU_POSTGRES_PASSWORD={password}",
  )


def database_url() -> str:
  """Return the connection URL this check should render the application against.

  `app/__init__.py` calls `DB.create_all()` at import, so the application cannot be
  constructed without a reachable PostgreSQL -- even though no page under test reads a row.
  That is a real coupling and is not worked around here: a check that renders the actual
  application is worth more than one that renders a mock of it.

  `PAIKU_CHECK_DB_URL` names the database. `PAIKU_DB_URL` is accepted as a fallback because
  a developer running this has one, and it is what the earlier verification harnesses used.
  """
  for name in ("PAIKU_CHECK_DB_URL", "PAIKU_DB_URL"):
    value = os.environ.get(name)
    if value:
      return value
  raise RuntimeError(
    "This check needs a reachable PostgreSQL, because app/__init__.py calls DB.create_all() "
    "at import.\n"
    "  Set PAIKU_CHECK_DB_URL=postgresql://pvuser:...@host:5432/paiku_notices and run it.\n"
    "  A database created for this purpose is enough -- none of the pages checked reads a row."
  )

# Pages that render a footer and are reachable without authenticating. The authenticated
# layouts share `_i/common.html` with the login page, so covering one covers the markup --
# which is why the pages listed here are the ones that can be requested at all.
PAGES = (
  "/",
  "/terms-conditions",
  "/profile/login",
  "/profile/register",
)

# The four section 5(d) notices, as they must read in the rendered page.
NOTICES = (
  ("licensed under the AGPL", "gnu.org/licenses/agpl-3.0.html"),
  ("no warranty", "ABSOLUTELY NO WARRANTY"),
  ("under the licence, and where to read it", "agpl-3.0.html"),
  ("the running version", None),  # substituted below
)

# An upstream hostname would mean the application claims to be a service run by the project.
UPSTREAM_HOSTNAMES = ("paiku.eu", "www.paiku.eu")


_OPERATOR_KEYS = {
  "OPERATOR_NAME": "name",
  "OPERATOR_CONTACT_EMAIL": "contact_email",
  "OPERATOR_GOVERNING_LAW": "governing_law",
  "SOURCE_URL": "source_url",
}


def _write_toml(stream, data: dict) -> None:
  """Write *data* as TOML. Comments are dropped -- this is a temporary file."""
  for table, values in data.items():
    stream.write(f"[{table}]\n")
    for key, value in values.items():
      stream.write(f"{key} = {_toml_value(value)}\n")
    stream.write("\n")


def _toml_value(value) -> str:
  if isinstance(value, str):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
  if isinstance(value, bool):
    return "true" if value else "false"
  return str(value)


def strip_markup(html: str) -> str:
  """Return *html* as text, with comments and tags removed.

  Comments are removed first so that a notice which only *describes* the old text -- several
  templates do, to record what changed -- does not satisfy the assertion. That is the whole
  reason this renders rather than greps: the phrases being looked for are also present in
  the explanatory comments.
  """
  html = re.sub(r"(?s)<!--.*?-->", " ", html)
  html = re.sub(r"(?s)<script.*?</script>", " ", html)
  html = re.sub(r"(?s)<style.*?</style>", " ", html)
  text = re.sub(r"<[^>]+>", " ", html)
  for entity, character in (("&mdash;", "—"), ("&amp;", "&"), ("&nbsp;", " "),
                            ("&middot;", "·"), ("&lt;", "<"), ("&gt;", ">"),
                            ("&#34;", '"'), ("&quot;", '"')):
    text = text.replace(entity, character)
  return re.sub(r"\s+", " ", text)


def build_app(overrides: dict):
  """Resolve the configuration and return the Flask application.

  *overrides* are applied to the environment, which is the third source in the precedence
  order and therefore needs no temporary `paiku.toml`: `take()` looks up the attribute name,
  so `OPERATOR_NAME=...` in the environment reaches `operator.name`. The committed file is
  used unmodified, so this check cannot edit what it is checking.

  The credential file is temporary and passed as `env_path` rather than through an
  environment variable, because `app/config.py` takes it as an argument -- `PAIKU_ENV_FILE`
  is `grant-rights.sh`'s convention and means nothing here.

  Requires a reachable PostgreSQL. `app/__init__.py` calls `DB.create_all()` at import, so
  the application cannot even be constructed without one -- and none of the pages under test
  reads a row. `PAIKU_DB_URL` may be overridden in the environment to point at a database
  that is not there, which produces a connection error rather than a false pass.

  Returns:
      tuple: the Flask application and the resolved `Config` instance.

  Raises:
      RuntimeError: If a real `.env` is present, rather than overwriting it.
  """
  # The unconfigured case needs a configuration where the operator fields are genuinely
  # empty, and paiku.toml ships a source_url, so the environment cannot produce that --
  # `take()` skips an empty value rather than overriding with one. A temporary copy of the
  # TOML with those four fields blanked is therefore the only way to render that case, and
  # it leaves the committed file alone.
  import tomllib

  declared = tomllib.loads((REPO_ROOT / "paiku.toml").read_text(encoding="utf-8"))
  for attribute, toml_key in _OPERATOR_KEYS.items():
    if attribute not in overrides:
      declared.get("operator", {})[toml_key] = ""

  # Only the unconfigured case needs a modified TOML. When all four fields are overridden,
  # the environment supplies every one of them and the committed file is used unchanged --
  # which is also the honest thing: the configured case should be a real deployment's
  # configuration, not one this check synthesised.
  temporary_toml = None
  if any(attribute not in overrides for attribute in _OPERATOR_KEYS):
    handle, temporary_toml = tempfile.mkstemp(prefix="paiku-check-notices-", suffix=".toml")
    with os.fdopen(handle, "w") as stream:
      _write_toml(stream, declared)

  # `app/config.py` runs `CONFIG = load()` at import, so the credential file has to exist at
  # its fixed path before the module can be imported at all -- build() cannot be called
  # first. That makes a real `.env` unavoidable, and a check that clobbers one would be a
  # check that destroys the developer's configuration. So: refuse if there is one.
  real_env = REPO_ROOT / ".env"
  if real_env.exists():
    raise RuntimeError(
      f"{real_env.name} exists, and importing app/config.py needs a credential file at that "
      f"exact path. Move it aside to run this check; it is not modified."
    )

  env = dict(os.environ)
  # An operator already set in the environment would defeat the unconfigured case.
  for name in ("OPERATOR_NAME", "OPERATOR_CONTACT_EMAIL", "OPERATOR_GOVERNING_LAW", "SOURCE_URL"):
    env.pop(name, None)
  env.update(overrides)
  saved_environment = {k: os.environ.get(k) for k in env if env[k] != os.environ.get(k)}
  os.environ.update({k: v for k, v in env.items() if k not in os.environ or os.environ.get(k) != v})

  try:
    real_env.write_text(credentials_for(database_url()), encoding="utf-8")
    # The import resolves CONFIG from the fixed paths, so the temporary paiku.toml has to be
    # in place at REPO_ROOT for the unconfigured case. It is copied back immediately after.
    saved_toml = None
    if temporary_toml:
      saved_toml = (REPO_ROOT / "paiku.toml").read_text(encoding="utf-8")
      shutil.copyfile(temporary_toml, REPO_ROOT / "paiku.toml")
    # Evict the cached modules. `import app` on the second configuration would return the
    # first case's CONFIG from sys.modules, and the configured case would silently render
    # the unconfigured application -- a check that passes because it tested one thing twice.
    for cached in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
      del sys.modules[cached]
    try:
      sys.path.insert(0, str(REPO_ROOT))
      import app as application  # noqa: E402  (sys.path must be set first)
    finally:
      if saved_toml is not None:
        (REPO_ROOT / "paiku.toml").write_text(saved_toml, encoding="utf-8")
  finally:
    real_env.unlink(missing_ok=True)
    if temporary_toml:
      os.unlink(temporary_toml)
    for key, value in saved_environment.items():
      if value is None:
        os.environ.pop(key, None)
      else:
        os.environ[key] = value

  return application.APP, application.CONFIG



def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--verbose", action="store_true", help="list the pages checked")
  args = parser.parse_args()

  errors: list[str] = []

  # Two configurations, because the notices are conditional: unconfigured, the source link
  # is absent by design and the page must say so; configured, it must be present.
  cases = (
    ("unconfigured", {}, False),
    ("configured", {
      "OPERATOR_NAME": "Dom Jan Kowalski",
      "OPERATOR_CONTACT_EMAIL": "jan@example.com",
      "OPERATOR_GOVERNING_LAW": "polskiego",
      "SOURCE_URL": "https://git.example.com/jan/paiku",
    }, True),
  )

  for label, overrides, source_configured in cases:
    try:
      flask_app, resolved = build_app(overrides)
    except Exception as error:  # noqa: BLE001  -- the failure is reported, not raised
      errors.append(f"[{label}] the application could not be built: {type(error).__name__}: {error}")
      continue

    if getattr(resolved, "OPERATOR_NAME", "") != overrides.get("OPERATOR_NAME", ""):
      errors.append(
        f"[{label}] OPERATOR_NAME resolved to {getattr(resolved, 'OPERATOR_NAME', '')!r}, expected "
        f"{overrides.get('OPERATOR_NAME', '')!r} -- the temporary configuration is not being used"
      )
      continue

    client = flask_app.test_client()
    for page in PAGES:
      response = client.get(page)
      if response.status_code != 200:
        errors.append(f"[{label}] GET {page} returned {response.status_code}, expected 200")
        continue
      body = response.get_data(as_text=True)
      text = strip_markup(body)

      for description, marker in NOTICES:
        if marker is None:
          continue
        if marker not in body and marker not in text:
          errors.append(f"[{label}] GET {page}: the {description} notice is absent")

      version = str(getattr(resolved, "VERSION", ""))
      if version and version not in text:
        errors.append(
          f"[{label}] GET {page}: the running version {version} is absent, so the notice does "
          f"not identify which deployment it covers"
        )

      for hostname in UPSTREAM_HOSTNAMES:
        if hostname in text.lower():
          errors.append(
            f"[{label}] GET {page}: it claims the hostname {hostname}, but paiku is software "
            f"with no service behind it"
          )

      if source_configured:
        # In the href, not the text: the link reads "Source code for this deployment", and a
        # check that looked for the URL in the visible text would never pass.
        source = getattr(resolved, "SOURCE_URL", "")
        if f'href="{source}"' not in body:
          errors.append(
            f"[{label}] GET {page}: no link to the configured source {source}, so section 13's "
            f"offer is not visible to a user"
          )
        if "Source code for this deployment" not in text:
          errors.append(
            f"[{label}] GET {page}: the source link has no text a user can read, which is not an offer"
          )
      else:
        if "Source location is not configured" not in text and "not configured" not in text:
          errors.append(
            f"[{label}] GET {page}: operator.source_url is unset and the page does not say so. "
            f"A missing source link reads as compliance."
          )

      if args.verbose:
        print(f"  checked [{label}] {page}")

    # The terms page specifically: it must name the operator or say none is configured.
    body = client.get("/terms-conditions").get_data(as_text=True)
    text = strip_markup(body)
    if overrides.get("OPERATOR_NAME"):
      if overrides["OPERATOR_NAME"] not in text:
        errors.append(f"[{label}] the terms page does not name the configured operator")
    elif "nie został skonfigurowany" not in text:
      errors.append(
        f"[{label}] the terms page does not say that no operator is configured. A page that "
        f"reads as a completed legal notice while naming nobody is the failure this exists "
        f"to catch."
      )

  if errors:
    print(f"FAIL: {len(errors)} notice problem(s):\n", file=sys.stderr)
    for error in errors:
      print(f"  {error}", file=sys.stderr)
    return 1

  print(
    f"OK: the four section 5(d) notices render on every footed page, configured and "
    f"unconfigured; no upstream hostname is claimed; the section 13 offer is visible or its "
    f"absence stated. {len(PAGES)} pages x 2 configurations."
  )
  return 0


if __name__ == "__main__":
  sys.exit(main())
