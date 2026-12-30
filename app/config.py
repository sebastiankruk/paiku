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
"""The application's configuration, read once and validated at import.

Two files and one rule:

  `paiku.toml`   committed.   every setting that is not a credential.
  `.env`         gitignored.  every credential.

Precedence is environment over `paiku.toml`, which is the order `docker compose`
already uses, and it is the only order: there is no third level and no default.
A setting that neither source supplies fails here, naming the key.

A missing value raises rather than falling back, so a deployment which cannot
work says so once, at startup, with the name of the setting. That is the whole
argument for validating here: a container that is misconfigured should fail to
start, not fail on request 4,001.

`Config` below declares the *names*, and no attribute carries a value. It used
to carry all twenty, and every one was identical to the value in `paiku.toml`,
which made this class a second copy of the committed file: deleting a key from
the file changed nothing observable, because the copy in here answered instead.
`paiku.toml` is where an operator sets a value; `grep` for a key tells you
whether anything reads it; and there is exactly one place to change one.

This module is the only place that opens a configuration file. Consumers import
from it; they do not read `paiku.toml` or `.env` themselves.
"""

import os

# tomllib is in the standard library from 3.11, and the project requires 3.12 -- so
# this is the plain import. It was a try/except with a `tomli` fallback while the
# deployment still ran 3.9; moving the deployment to 3.12 in 0.13.0 made the fallback
# unreachable, and a fallback nobody can reach is a second way to read TOML that
# nothing tests.
import tomllib
from datetime import timedelta  # noqa: E402  pylint: disable=wrong-import-position
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = REPO_ROOT / "paiku.toml"
ENV_FILE = REPO_ROOT / ".env"

# Credentials the application requires. A deployment missing any of these cannot
# work, and each is absent from `paiku.toml` by rule rather than by accident, so
# they are listed here rather than discovered.
REQUIRED_CREDENTIALS = (
  ("PAIKU_SECRET_KEY", "signs session cookies and password-reset tokens; anyone holding it can "
                      "authenticate as any user"),
  ("PAIKU_SECURITY_PASSWORD_SALT", "salts password-reset and email-confirmation tokens"),
  ("PAIKU_DB_URL", "the PostgreSQL connection URL; without it the application has no database"),
  ("PAIKU_POSTGRES_PASSWORD", "the password setup/grant-rights.sh gives the database role; it "
                              "must match the password inside PAIKU_DB_URL"),
)


def as_days(key: str, value: object) -> timedelta:
  """Coerce a value to a timedelta of days, or refuse it.

  The one setting whose declared unit is not its type. `paiku.toml` says
  `permanent_lifetime_days = 7` because a bare number in a configuration file is
  ambiguous, and Flask's `PERMANENT_SESSION_LIFETIME` wants a timedelta.

  Args:
      key (str): The setting's name, for the error message.
      value (object): The value to coerce.

  Returns:
      timedelta: The value as a timedelta.

  Raises:
      ConfigError: If the value is not a whole number of days.
  """
  return timedelta(days=as_int(key, value))


class ConfigError(RuntimeError):
  """Raised when the configuration cannot be used.

  A subclass of RuntimeError so that a caller which only wants to know "did
  startup work" can catch one exception type, while a caller that wants to show
  a person something readable still gets a message rather than a traceback.
  """


def read_env_file(path: Path) -> dict:
  """Read a `.env` file into a dict.

  Deliberately not `python-dotenv`, and deliberately not a shell `source`: the
  format is `KEY=value` with `#` comments, and a reader for it is twenty lines
  with no behaviour to get wrong. Sourcing would *execute* the file, which means
  a generated password containing `$(...)` or a backtick would be run.

  A value may be quoted; the quotes are stripped and nothing inside them is
  interpreted, so a password containing `#` survives. An unquoted value runs to
  the end of the line, minus a trailing comment introduced by ` #` — a `#` not
  preceded by whitespace is part of the value, because generated passwords
  contain them.

  Args:
      path (Path): The file to read.

  Returns:
      dict: Every key and value, with the later occurrence of a key winning.
  """
  values = {}
  if not path.exists():
    return values

  for raw in path.read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if not line or line.startswith("#"):
      continue
    if line.startswith("export "):
      line = line[len("export ") :].lstrip()
    key, separator, value = line.partition("=")
    if not separator:
      continue
    key = key.strip()
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
      value = value[1:-1]
    else:
      head, marker, tail = value.partition(" #")
      value = head if marker else value
    if key:
      values[key] = value
  return values


def read_config_file(path: Path) -> dict:
  """Read `paiku.toml` into a flat dict of dotted keys.

  Nested tables are flattened, so `[mail] server` arrives as `mail.server` and
  a consumer reads `CONFIG["mail.server"]` regardless of how the file nests it.
  Flat keys are what make `scripts/check_config.py` able to tell, from a key
  alone, whether anything reads it.

  Args:
      path (Path): The file to read.

  Returns:
      dict: Every declared key with its value.

  Raises:
      ConfigError: If the file is absent or is not valid TOML.
  """
  if not path.exists():
    raise ConfigError(
      f"{path.name} not found at {path}.\n"
      f"It declares every setting that is not a credential, and is committed, so a checkout\n"
      f"without it is a broken checkout rather than an unconfigured one. If you are running\n"
      f"from somewhere other than the repository root, that is the problem."
    )
  try:
    with open(path, "rb") as handle:
      parsed = tomllib.load(handle)
  except tomllib.TOMLDecodeError as error:
    raise ConfigError(
      f"{path.name} is not valid TOML: {error}\n"
      f"A syntax error here stops the application at startup rather than at the setting\n"
      f"that depends on it, so nothing below this line is checked."
    ) from error

  flat = {}
  for table, value in parsed.items():
    if isinstance(value, dict):
      for key, nested in value.items():
        flat[f"{table}.{key}"] = nested
    else:
      flat[table] = value
  return flat


def as_bool(key: str, value: object) -> bool:
  """Coerce a TOML or environment value to a bool, or refuse it.

  Args:
      key (str): The setting's name, for the error message.
      value (object): The value to coerce.

  Returns:
      bool: The value as a bool.

  Raises:
      ConfigError: If the value is not a bool or a recognised spelling of one.
  """
  if isinstance(value, bool):
    return value
  text = str(value).strip().lower()
  if text in ("1", "true", "yes", "on"):
    return True
  if text in ("0", "false", "no", "off"):
    return False
  raise ConfigError(
    f"{key} is '{value}', which is not a boolean.\n"
    f"Accepted: true, false, 1, 0, yes, no, on, off (case-insensitive)."
  )


def as_int(key: str, value: object) -> int:
  """Coerce a TOML or environment value to an int, or refuse it.

  Args:
      key (str): The setting's name, for the error message.
      value (object): The value to coerce.

  Returns:
      int: The value as an int.

  Raises:
      ConfigError: If the value is not an integer.
  """
  if isinstance(value, bool):
    raise ConfigError(f"{key} is '{value}', which is a boolean; it needs to be a number.")
  try:
    return int(str(value).strip())
  except (TypeError, ValueError) as error:
    raise ConfigError(
      f"{key} is '{value}', which is not a number.\n"
      f"It needs an integer; a decimal point, a unit or a trailing word is not one."
    ) from error


def as_float(key: str, value: object) -> float:
  """Coerce a TOML or environment value to a float, or refuse it."""
  if isinstance(value, bool):
    raise ConfigError(f"{key} is '{value}', which is a boolean; it needs to be a number.")
  try:
    return float(str(value).strip())
  except (TypeError, ValueError) as error:
    raise ConfigError(
      f"{key} is '{value}', which is not a decimal number."
    ) from error


def as_optional_str(key: str, value: object) -> str:
  """Coerce a TOML or environment value to a str, allowing an empty one.

  Used for the `[operator]` fields. `as_str` refuses an empty value, which is right for a
  setting the application cannot run without and wrong for one whose absence the UI is
  designed to report: a fresh deployment has no operator configured, and refusing to start
  would mean the page that explains how to configure one is unreachable.

  Args:
      key (str): The setting's name, for the error message.
      value (object): The value to coerce.

  Returns:
      str: The value as a str, or "" when it is empty.

  Raises:
      ConfigError: If the value is a nested table.
  """
  if isinstance(value, dict):
    raise ConfigError(f"{key} is a table, not a value.")
  return str(value).strip()


def as_str(key: str, value: object) -> str:
  """Coerce a TOML or environment value to a str, refusing an empty one.

  Args:
      key (str): The setting's name, for the error message.
      value (object): The value to coerce.

  Returns:
      str: The value as a str.

  Raises:
      ConfigError: If the value is empty or is a nested table.
  """
  if isinstance(value, dict):
    raise ConfigError(f"{key} is a table, not a value.")
  text = str(value).strip()
  if not text:
    raise ConfigError(f"{key} is empty. Give it a value, or remove it if the setting is not wanted.")
  return text


class Config:
  """Every setting the application reads, resolved once.

  The attributes are resolved at import so that a missing value raises here rather
  than at first use. Consumers read them as `CONFIG.MAIL_PORT` or, more usually,
  through Flask's `app.config`, which is populated from this object.

  **No attribute carries a default.** Every value comes from `paiku.toml` or from the
  environment, so there is exactly one place to change one. This class used to declare
  all twenty, and every one of them was identical to the value in `paiku.toml` -- which
  meant deleting a key from the file silently reverted to the copy in here, and the
  check that is supposed to notice a setting nothing declares had nothing to notice.
  Two homes for a value is one home too many.
  """

  # -- credentials ---------------------------------------------------------
  PAIKU_SECRET_KEY: str
  PAIKU_SECURITY_PASSWORD_SALT: str
  PAIKU_DB_URL: str
  PAIKU_POSTGRES_PASSWORD: str

  # Flask and its extensions read these by convention, so the names are
  # unchanged from the configuration file they replace.
  SECRET_KEY: bytes
  SECURITY_PASSWORD_SALT: bytes
  SQLALCHEMY_DATABASE_URI: str
  SQLALCHEMY_TRACK_MODIFICATIONS: bool

  # -- [application] -------------------------------------------------------
  DEBUG: bool
  PUBLIC_URL: str
  TRUSTED_PROXY_HOPS: int
  RATELIMIT_ENABLED: bool
  RATELIMIT_DEFAULT: str
  RATELIMIT_LOGIN: str

  # -- [session] -----------------------------------------------------------
  SESSION_TYPE: str
  SESSION_COOKIE_NAME: str
  SESSION_COOKIE_SECURE: bool
  SESSION_COOKIE_HTTPONLY: bool
  SESSION_COOKIE_SAMESITE: str
  PERMANENT_SESSION_LIFETIME: timedelta
  WTF_CSRF_TIME_LIMIT: int

  # -- [mail] --------------------------------------------------------------
  MAIL_SERVER: str
  MAIL_PORT: int
  MAIL_USE_SSL: bool
  MAIL_USE_TLS: bool
  MAIL_DEFAULT_SENDER: str

  # -- [logging] -----------------------------------------------------------
  LOGGING_FILE: str
  LOGGING_FORMAT: str
  LOGGING_DATEFMT: str
  LOGGING_LEVEL: str

  # -- [observability] -----------------------------------------------------
  OTEL_SERVICE_NAME: str
  OTEL_TRACES_EXPORTER: str
  OTEL_LOGS_EXPORTER: str
  OTEL_EXPORTER_OTLP_ENDPOINT: str
  OTEL_LOG_FORMAT: str

  # -- [formatting] --------------------------------------------------------
  DATE_FORMAT: str
  DATE_TIMEZONE: str

  # -- [operator] ----------------------------------------------------------
  # Who runs this deployment. See the [operator] table in paiku.toml for why these are
  # settings rather than constants: the terms page used to name a company as the data
  # controller, and it cannot, because whoever installs paiku is whoever runs it.
  OPERATOR_NAME: str
  OPERATOR_CONTACT_EMAIL: str
  OPERATOR_GOVERNING_LAW: str

  # The corresponding source, for the section 13 notice in the footer.
  SOURCE_URL: str

  # -- [ingest] ------------------------------------------------------------
  PAGE_LOAD_TIMEOUT: int
  SOLAREDGE_DAILY_CALL_CAP: int
  SOLAREDGE_MAX_CALLS_PER_SYNC: int
  SOLAREDGE_TOKEN_URL: str
  SOLAREDGE_AUTHORIZE_URL: str
  SOLAREDGE_CLIENT_ID: str
  SOLAREDGE_CLIENT_SECRET: str

  # -- [database] ----------------------------------------------------------
  # No host, port or database name: PAIKU_DB_URL is the connection, and it is a
  # credential. See the note in paiku.toml.
  SQLALCHEMY_POOL_RECYCLE: int
  SQLALCHEMY_POOL_TIMEOUT: int
  SQLALCHEMY_PRE_PING: bool

  # -- [savings] -----------------------------------------------------------
  SAVINGS_ENABLED: bool
  SAVINGS_DEPOSIT_COEF: float
  SAVINGS_CURRENCY: str
  SAVINGS_LOCALE: str


def build(config_path: Path = CONFIG_FILE, env_path: Path = ENV_FILE, environ=None) -> dict:
  """Resolve every setting, or raise naming the first that cannot be used.

  The arguments exist so this is testable without writing files: a test supplies
  a dict where the files would go.

  Args:
      config_path (Path): Where `paiku.toml` is.
      env_path (Path): Where `.env` is.
      environ (dict): The environment, defaulting to `os.environ`.

  Returns:
      dict: Every resolved setting, keyed by the attribute name above.

  Raises:
      ConfigError: If a credential is absent or a value cannot be used.
  """
  environment = dict(os.environ if environ is None else environ)
  declared = read_config_file(config_path)

  # .env is read into the environment rather than consulted separately, so that
  # precedence is one lookup rather than two rules: an environment variable
  # already set wins, because a real environment variable is a more explicit
  # statement than a file.
  for key, value in read_env_file(env_path).items():
    environment.setdefault(key, value)

  # The environment is asked for a setting under several spellings, and the
  # upper-cased underscored form of every `paiku.toml` key is registered from the
  # file as well -- so that `MAIL.PORT` written in a `.env` reaches the same
  # setting that `mail.port` in the file does. Registering it here rather than
  # at lookup time means the two spellings cannot drift apart.
  for key in declared:
    environment.setdefault(key.upper().replace(".", "_"), declared[key])

  resolved = {}

  def take(attribute: str, key: str = None, cast=None):
    """Resolve one setting, preferring the environment.

    Two environment spellings are accepted for a non-credential setting: the
    attribute name it is stored under (`MAIL_PORT`) and its key in `paiku.toml`
    (`mail.port`), upper-cased and with dots as underscores (`MAIL.PORT`). Both
    spellings exist because both are what a person will try — the attribute name
    because that is what the error message says, the dotted form because that is
    what the file says — and accepting only one of them produces the worst
    failure available: a variable that is set, ignored, and silently overridden
    by the file. That is how a deployment ends up running with a value nobody
    intended.

    The dotted form is not a legal shell identifier, so it is only reachable
    from a `.env` file; the upper-cased underscored form works in both.

    Args:
        attribute (str): The name to store it under.
        key (str): The key in `paiku.toml`, defaulting to the attribute.
        cast (callable): How to coerce it, or None to leave it a str.

    Returns:
        The resolved value, or None when neither source supplies it.
    """
    for source_key in filter(None, (attribute, key, key.upper().replace(".", "_") if key else None)):
      if source_key in environment and environment[source_key] != "":
        raw = environment[source_key]
        return cast(source_key, raw) if cast else str(raw)
    if key and key in declared:
      raw = declared[key]
      return cast(key, raw) if cast else str(raw)
    return None

  def require(attribute: str, purpose: str):
    """Resolve a credential that the application cannot start without.

    Args:
        attribute (str): The name to store it under.
        purpose (str): What breaks without it, for the message.

    Returns:
        str: The credential's value.

    Raises:
        ConfigError: If it is absent or empty.
    """
    value = take(attribute)
    if not value:
      raise ConfigError(
        f"{attribute} is not set, and the application cannot start without it: {purpose}.\n"
        f"Set it in {env_path.name} (see {env_path.name}.example) or in the environment."
      )
    resolved[attribute] = value
    return value

  # Credentials first: a deployment missing one has a worse problem than one
  # with a bad boolean, and the credential is the more likely omission on a
  # fresh checkout.
  for attribute, purpose in REQUIRED_CREDENTIALS:
    require(attribute, purpose)

  # The two places the database password is written down must agree, because a
  # deployment where they do not fails with an authentication error that reads
  # as a PostgreSQL problem and is not.
  url_password = ""
  if "@" in resolved["PAIKU_DB_URL"]:
    _, _, tail = resolved["PAIKU_DB_URL"].partition("://")
    credentials_part, _, _ = tail.partition("@")
    if ":" in credentials_part:
      url_password = credentials_part.split(":", 1)[1]
  if url_password and url_password != resolved["PAIKU_POSTGRES_PASSWORD"]:
    raise ConfigError(
      "PAIKU_POSTGRES_PASSWORD does not match the password inside PAIKU_DB_URL.\n"
      "They must be the same value: the application authenticates with the URL and\n"
      "setup/grant-rights.sh gives the role the other one, so a deployment where they differ\n"
      "fails to connect with an authentication error that looks like a PostgreSQL fault."
    )

  resolved["SECRET_KEY"] = resolved["PAIKU_SECRET_KEY"].encode("utf-8")
  resolved["SECURITY_PASSWORD_SALT"] = resolved["PAIKU_SECURITY_PASSWORD_SALT"].encode("utf-8")
  resolved["SQLALCHEMY_DATABASE_URI"] = resolved["PAIKU_DB_URL"]
  resolved["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

  settings = (
    # (attribute, paiku.toml key, cast)
    #
    # Read by scripts/check_config.py, which pairs each key with the attribute that
    # consumes it and fails if nothing reads it. That is why every key is listed here
    # even where the consumer is a library rather than this repository: an entry the
    # check cannot account for is indistinguishable from a dead one.
    ("DEBUG", "application.debug", as_bool),
    ("TRUSTED_PROXY_HOPS", "application.trusted_proxy_hops", as_int),
    ("RATELIMIT_ENABLED", "application.ratelimit_enabled", as_bool),
    ("RATELIMIT_DEFAULT", "application.ratelimit_default", as_str),
    ("RATELIMIT_LOGIN", "application.ratelimit_login", as_str),
    ("SESSION_TYPE", "session.type", as_str),
    ("SESSION_COOKIE_NAME", "session.cookie_name", as_str),
    ("SESSION_COOKIE_SECURE", "session.cookie_secure", as_bool),
    ("SESSION_COOKIE_HTTPONLY", "session.cookie_httponly", as_bool),
    ("SESSION_COOKIE_SAMESITE", "session.cookie_samesite", as_str),
    ("PERMANENT_SESSION_LIFETIME", "session.permanent_lifetime_days", as_days),
    ("WTF_CSRF_TIME_LIMIT", "session.csrf_time_limit", as_int),
    ("PUBLIC_URL", "application.public_url", as_str),
    ("MAIL_SERVER", "mail.server", as_str),
    ("MAIL_PORT", "mail.port", as_int),
    ("MAIL_USE_SSL", "mail.use_ssl", as_bool),
    ("MAIL_USE_TLS", "mail.use_tls", as_bool),
    ("MAIL_DEFAULT_SENDER", "mail.default_sender", as_str),
    ("LOGGING_FILE", "logging.file", as_str),
    ("LOGGING_FORMAT", "logging.format", as_str),
    ("LOGGING_DATEFMT", "logging.date_format", as_str),
    ("LOGGING_LEVEL", "logging.level", as_str),
    ("OTEL_SERVICE_NAME", "observability.otel_service_name", as_str),
    ("OTEL_TRACES_EXPORTER", "observability.otel_traces_exporter", as_str),
    ("OTEL_EXPORTER_OTLP_ENDPOINT", "observability.otel_exporter_otlp_endpoint", as_str),
    ("OTEL_LOG_FORMAT", "observability.otel_log_format", as_str),
    ("DATE_FORMAT", "formatting.date_format", as_str),
    ("DATE_TIMEZONE", "formatting.timezone", as_str),
    ("PAGE_LOAD_TIMEOUT", "ingest.page_load_timeout", as_int),
    ("SOLAREDGE_DAILY_CALL_CAP", "ingest.solaredge_daily_call_cap", as_int),
    ("SOLAREDGE_MAX_CALLS_PER_SYNC", "ingest.solaredge_max_calls_per_sync", as_int),
    ("SOLAREDGE_TOKEN_URL", "ingest.solaredge_token_url", as_str),
    ("SOLAREDGE_AUTHORIZE_URL", "ingest.solaredge_authorize_url", as_str),
    # as_optional_str, not as_str: these may legitimately be unset, and the terms page and
    # the registration page both render an explicit placeholder saying so. An application
    # that refuses to start without an operator name cannot show the page that asks for one.
    ("OPERATOR_NAME", "operator.name", as_optional_str),
    ("OPERATOR_CONTACT_EMAIL", "operator.contact_email", as_optional_str),
    ("OPERATOR_GOVERNING_LAW", "operator.governing_law", as_optional_str),
    ("SOURCE_URL", "operator.source_url", as_optional_str),
    ("SQLALCHEMY_POOL_RECYCLE", "database.pool_recycle", as_int),
    ("SQLALCHEMY_POOL_TIMEOUT", "database.pool_timeout", as_int),
    ("SQLALCHEMY_PRE_PING", "database.pool_pre_ping", as_bool),
    ("SAVINGS_ENABLED", "savings.enabled", as_bool),
    ("SAVINGS_DEPOSIT_COEF", "savings.deposit_coef", as_float),
    ("SAVINGS_CURRENCY", "savings.currency", as_str),
    ("SAVINGS_LOCALE", "savings.locale", as_str),
  )

  # Every one of these must resolve. `Config` declares no defaults, so a key missing
  # from both paiku.toml and the environment is a configuration the application cannot
  # use -- and it fails here, naming the key and the file that should carry it, rather
  # than at first use.
  #
  # `take` returning None means neither source supplied it. That used to be survivable:
  # the class default answered instead. Now it is an error, which is the point -- a
  # value that exists in two places has two answers to "what happens if I remove this
  # key", and the second one was silent.
  for attribute, key, cast in settings:
    value = take(attribute, key, cast)
    if value is None:
      raise ConfigError(
        f"{key} is not set, and the application cannot start without it.\n"
        f"It is declared in {config_path.name}, which is committed; add it there, or set\n"
        f"{attribute} in the environment. There is no built-in default: {key} has one\n"
        f"place to be declared, and this is it."
      )
    resolved[attribute] = value

  # Mail credentials are optional in the sense that the application starts
  # without them — and then a password reset tells a user an email was sent that
  # was not. Refusing to start would be worse than useless for a deployment that
  # only reads data, so they resolve to None and the mailer's failure is its
  # own, at send time.
  resolved["MAIL_USERNAME"] = take("MAIL_USERNAME") or ""
  resolved["MAIL_PASSWORD"] = take("MAIL_PASSWORD") or ""

  # Service-level SolarEdge API V2 OAuth application credentials (optional at startup;
  # when both are set, users see the one-click "Connect SolarEdge" button).
  resolved["SOLAREDGE_CLIENT_ID"] = take("PAIKU_SOLAREDGE_CLIENT_ID") or ""
  resolved["SOLAREDGE_CLIENT_SECRET"] = take("PAIKU_SOLAREDGE_CLIENT_SECRET") or ""

  # Optional OpenObserve credentials (used by docker-compose.monitoring.yml / OTel collector).
  resolved["OPENOBSERVE_ROOT_USER"] = take("OPENOBSERVE_ROOT_USER") or ""
  resolved["OPENOBSERVE_ROOT_PASSWORD"] = take("OPENOBSERVE_ROOT_PASSWORD") or ""
  resolved["OPENOBSERVE_BASIC_AUTH"] = take("OPENOBSERVE_BASIC_AUTH") or ""
  # Optional log-exporter override (defaults to OTEL_TRACES_EXPORTER when unset so
  # existing deployments do not need to add a new required key to paiku.toml).
  resolved["OTEL_LOGS_EXPORTER"] = take("OTEL_LOGS_EXPORTER") or ""

  # The demonstration tenant's credentials, for the same reason and with the same caveat
  # as the mail pair: optional, defaulting to the values app/demo.py used to hold as
  # literals. They are resolved here rather than read in app/demo.py so that
  # app/config.py stays the only module that consults the environment -- a rule
  # scripts/check_config.py enforces, and it is worth more than the three lines it would
  # save to read them where they are used.
  #
  # Read the note in app/demo.py before treating DEMO_PASSWORD as protection:
  # UserModel.check_password returns True for any password on a demo tenant, so none of
  # the three restricts access yet. security-hardening closes that.
  resolved["DEMO_EMAIL"] = take("PAIKU_DEMO_EMAIL") or "demo@example.com"
  resolved["DEMO_LOGIN"] = take("PAIKU_DEMO_LOGIN") or "demo_paiku"
  resolved["DEMO_PASSWORD"] = take("PAIKU_DEMO_PASSWORD") or "demo"

  if resolved.get("MAIL_USE_SSL") and resolved.get("MAIL_USE_TLS"):
    raise ConfigError(
      "mail.use_ssl and mail.use_tls are both true.\n"
      "Python's smtplib treats them as mutually exclusive: 465 uses SSL, 587 uses STARTTLS.\n"
      "Set the one that matches mail.port."
    )

  return resolved


def load() -> Config:
  """Build the configuration and return it as a `Config` instance.

  Returns:
      Config: Every setting resolved.

  Raises:
      ConfigError: Propagated from `build`.
  """
  resolved = build()
  instance = Config()
  for attribute, value in resolved.items():
    setattr(instance, attribute, value)
  return instance


CONFIG = load()
