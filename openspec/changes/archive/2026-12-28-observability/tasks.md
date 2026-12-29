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

## 1. Choose the store before committing to it

- [x] 1.1 Stand up a candidate store as a throwaway service with a persistent volume and an
      HTTP ingestion endpoint, and verify it accepts a log line in the format `paiku.toml`
      declares — `%(asctime)s %(levelname)-8s %(name)-8s %(message)s` with
      `date_format = %Y-%m-%d-%H:%M:%S` — rather than a format taken from the deleted Vector
      configuration, whose paiku parser had not matched this since the format changed
- [x] 1.2 Attempt the query this change exists to answer — errors in a time window, filtered by
      component — against the candidate, and record whether it is answerable without learning a
      query language first
- [x] 1.3 Based on 1.2, record the chosen store and the reason in this change's design, and verify
      the choice is one the operator can maintain alone

## 2. The store as a service

- [x] 2.1 Declare the store as a service with a persistent volume, no public port, and a health
      check, and verify it starts and stays healthy
- [x] 2.2 Declare a retention period where the service is defined rather than leaving the store's
      default, and verify records older than the period are discarded
- [x] 2.3 Declare the store's own credentials in `.env` and add them to `.env.example`, and verify
      no credential appears in a committed file
- [x] 2.4 Pin the log collector's version in its service definition, and verify a restart uses the
      pinned version
- [x] 2.5 Verify a restart of the store with its volume attached retains previously collected
      records, and that a restart of the collector resumes reading its sources without
      re-delivering what it already delivered

## 3. Write the collector

The file this replaces was deleted in 0.11.0 with the legacy log-shipping configuration, so this
is a new file rather than an edit. The legacy pipeline previously defined three
sources (`/var/log/nginx/*.log`, `/var/log/postgresql/*.log`, `/var/log/paiku/*.log`, all with
`read_from = beginning` and `ignore_older_secs = 600`), four PostgreSQL regexes covering the
Debian and Red Hat layouts, and one paiku parser that no longer matched the log format.

- [x] 3.1 Write the collector configuration with the three sources and a sink to the store that
      reads its URL and credentials from the environment, and verify records arrive
- [x] 3.2 Write the PostgreSQL parsers against all four layouts the deleted file carried, and
      verify each is exercised by a real line in the layout it claims — a parser that matches
      nothing produces an empty store rather than an error, which is how the deleted paiku
      parser went unnoticed for years
- [x] 3.3 Write the paiku parser against the format `paiku.toml` declares, and verify against a
      real log line that all four fields are extracted: timestamp, level, logger name, message
- [x] 3.4 Write `scripts/check_collector.py` failing on a credential in the committed file, on a
      reference to a retired destination, and on a token-shaped value in a source, transform or
      sink name
- [x] 3.5 Add the check to `.github/workflows/quality.yml` running on every branch, and verify it
      is green on a conforming tree

## 4. Reconcile the log path

- [x] 4.1 Reconcile `LOGGING_FILE` in `paiku.toml` with the path the collector reads. The
      deleted file read `/var/log/paiku/*.log` while `paiku.log` was relative, so two committed
      declarations disagreed about where the log is; verify records arrive from the application
- [x] 4.2 Verify every component with an expected log stream is reported by the store as
      collected from, and that a source that stops reporting is distinguishable from one that
      never existed

## 5. Fields

- [x] 5.1 Verify a collected application line has its timestamp, level, logger name and message as
      separately queryable fields, and that no information in the line is discarded
- [x] 5.2 Verify an error query selects on the level and timestamp fields without matching a
      substring of the message
- [x] 5.3 Verify a component query returns that component's records and excludes the others
- [x] 5.4 Extract further fields out of the message only where 1.2's query needs them, as a
      separate commit from collection, and verify collection is unaffected by that change

## 6. Verification

- [x] 6.1 Verify every requirement in `specs/log-collection/spec.md` is exercised by a rehearsal,
      and record the result
- [x] 6.2 Verify no credential, and no reference to the retired destination, exists in any
      committed file, by grepping the whole repository
- [x] 6.3 Verify the store is not exposed publicly, and that reaching it requires the same proxy
      path as the rest of the deployment
- [x] 6.4 Record in `CHANGELOG.md` that the application still logs at `DEBUG` unconditionally and
      that the level is not yet a setting, so the next reader does not read the store's volume as
      evidence that DEBUG is appropriate
- [x] 6.5 Update `docs/RELEASE_PROCESS.md` and `docs/CONTRIBUTING.md` with where logs go, how to
      query them, and that the collector configuration holds no credential