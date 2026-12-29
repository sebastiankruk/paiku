# Security policy

## Reporting a vulnerability

**Do not open a public issue.**

Email the maintainer directly. The address is in the commit metadata of any file:

```sh
git log -1 --format='%ae'
```

Which is `dev@kruk.me`.

There is no security tab, no bug-bounty programme, and no PGP key. A disclosure address and a
promise to respond is the whole mechanism. If you would rather not use email, open a public issue
containing only the word "security" and nothing else, and expect to be asked for a route.

**Please do.** An issue that says a vulnerability exists, with no detail, is not a disclosure and
costs nothing.

### What to include

- What the vulnerability is, and what an attacker gets.
- How to reach it: the route, the setting, the query.
- A reproduction if you have one.
- Which version. `paiku --version` does not exist; the version is in the footer of any page, or
  `python3 scripts/version.py check`.

### What happens next

An acknowledgement, then a fix, then a release, then a note in `CHANGELOG.md`. If a report turns
out not to be a vulnerability, you will be told that plainly and it will not be dismissed.

## Supported versions

Only the newest released version receives fixes.

| Version | Supported |
| --- | --- |
| 0.19.x and later | yes |
| 0.10.x – 0.11.x | security fixes only (upgrade to 0.19.0 recommended) |
| 0.9.x and older | no — the configuration surface was rewritten |

`CHANGELOG.md` records what changed and `docs/ROADMAP.md` says what is planned.

## What is known to be wrong

Stated here rather than in a tracker, because a tracker entry is not a disclosure and this is
where someone assessing the risk would look.

**Net-billing settlement is not modelled.** Only net-metering (*opust*) is implemented in
`/dashboard/gain`. Figures are estimates derived from metered flows and stored tariff periods;
your electricity provider's invoice is always the authority. See
[`docs/SAVINGS.md`](docs/SAVINGS.md).

Tenant isolation, CSRF protection (`Flask-WTF`), authentication rate limiting (`Flask-Limiter`),
removal of the demo-tenant password bypass, encrypted non-echoing credentials, dependency
vulnerability scanning (`pip-audit`, `npm audit`, Dependabot), and automated real-PostgreSQL
security tests all shipped in `0.19.0`.

## Reporting a scrape problem

The consumption scraper reads a customer portal, so it breaks when that portal changes. That is a
bug rather than a vulnerability, and it is welcome as a public issue — provided you do not include
your own credentials, a session cookie, or a screenshot containing either.

Do not post your `PAIKU_DB_URL`, your SolarEdge client secret, token or API key, or a cookie.
If a report needs one of those to be understood, send it by email instead.

## Credentials

paiku stores credentials in one place and nowhere else:

| | |
| --- | --- |
| `PAIKU_SECRET_KEY` | Signs session cookies and password-reset tokens. **Anyone holding it can authenticate as any user.** |
| `PAIKU_SECURITY_PASSWORD_SALT` | Salts reset and confirmation tokens |
| `PAIKU_DB_URL` | The database connection, password included |
| `PAIKU_POSTGRES_PASSWORD` | The same password, for the role |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | For password-reset email |
| `PAIKU_SOLAREDGE_CLIENT_ID`, `PAIKU_SOLAREDGE_CLIENT_SECRET` | Optional service-level SolarEdge API v2 OAuth application credentials |
| `OPENOBSERVE_ROOT_USER`, `OPENOBSERVE_ROOT_PASSWORD`, `OPENOBSERVE_BASIC_AUTH` | OpenObserve / OTel collector credentials for the monitoring stack |

They go in `.env`, which is gitignored, and `paiku.toml` — which is committed — holds every
setting that is *not* a credential. `scripts/check_config.py` fails if a credential-shaped key
appears in the committed file, so the two cannot drift.

To rotate the database password: change both `PAIKU_DB_URL` and `PAIKU_POSTGRES_PASSWORD`, then
run `./setup/grant-rights.sh mk.users.sql`, which alters the role to the current value.

A credential committed by accident should be treated as disclosed and rotated. Removing it in a
later commit does not un-publish it.

The scan that catches the next one exists:

```sh
python scripts/run_secret_scan.py
```

It runs [gitleaks](https://github.com/gitleaks/gitleaks) twice, because the two catch different
mistakes. **The full history** catches a secret that was committed once and deleted in the next
commit — the tree is clean and the history is not. **The working tree** catches a secret that has
not been committed yet, which `gitleaks git` cannot see because there is no commit to see.

Three things about how it behaves, because they are choices rather than defaults:

- **It fails closed.** Missing `gitleaks`, or a version other than the pinned one, is a non-zero
  exit and not a skip. A scan that cannot run and exits 0 is a green build over a repository
  nobody looked at, which is worse than no scan.
- **It refuses a version it was not written for.** The rules are part of the gate, so an unpinned
  scanner means the gate's meaning changes without a commit here. Upgrading is deliberate: run it,
  read what the new rules find, then raise `PINNED_VERSION`.
- **There is no path allowlist.** `.gitleaks.toml` extends gitleaks' default rules unmodified and
  suppresses no path, because the scan was measured before the allowlist was written and found
  nothing to suppress. An allowlist entry with nothing behind it is a path where a real credential
  becomes invisible.

Its boundary is what git would commit: gitleaks skips gitignored paths, so `.context/`, `.agent/`,
`.caim/` and `dist/` are not scanned — correct, since a gitignored path cannot be committed.

### The two repositories, and why one of them starts at a single commit

paiku has two repositories and they are not the same thing:

| | |
| --- | --- |
| [`sebastiankruk/paiku`](https://github.com/sebastiankruk/paiku) | The published one. **One commit**, no parent. Currently private. |
| `sebastiankruk/paiku-arch` | Private. 595 commits reachable from `main`, from 2022-04-08. Never published. |

The published repository starts from a single parentless commit rather than a rewritten history,
and that was a decision rather than a convenience. The earlier development history contained
historical credentials that cannot be un-published once committed. They are completely removed
from the current tree, but removing a string from a tree does not remove it from historical
commits — and a published repository cannot un-publish a commit. So the published one begins where
there is nothing to sweep: those credentials are absent by construction rather than by scrubbing,
and there is no earlier version for any tool to reach. Details of the historical findings are
intentionally omitted.

**What that means practically:** if you have a clone of `paiku-arch`, it contains those historical
findings in its history and deleting the working copy is what removes them from your disk. A clone
of `paiku` contains none.

Each of the historical findings is inactive, expired, or removed along with the component that read
it, and no active deployment depends on them.

`scripts/run_secret_scan.py` reports the scan green on `paiku-arch` because the two flagged
historical commits are listed strictly by fingerprint in `.gitleaksignore`. That is a decision to
accept two known historical findings so that a *new* one fails — not a claim that the legacy
history is clean. On the published repository the same scan needs nothing allowlisted, because
there is no legacy history to allowlist.

## Dependencies

`requirements.txt` pins the versions that matter and `pyproject.toml` declares `>=3.12`. Both are
committed and both are checked by `scripts/check_config.py`.

The front-end libraries vendored into `app/static/` are copies: ApexCharts, bootstrap-table,
Moment.js, daterangepicker, Bootstrap Cookie Alert, Bootstrap and two Start Bootstrap templates.
They are not fetched at build time.

They are licensed permissively — MIT throughout, with part of ApexCharts under MPL 2.0 — which
is one-way compatible with AGPL-3.0, so combining them with paiku and distributing the combined
work under AGPL-3.0 is permitted. What their licences require is attribution, and that is
checked rather than asserted: [`app/static/THIRD-PARTY.md`](app/static/THIRD-PARTY.md) records
each file, its version, its licence and where its notice lives, and
`python scripts/check_third_party.py` fails when one stops matching.

Two of them were not carrying a notice at all until 0.11.0. `moment.min.js` is byte-identical to
upstream `moment@2.24.0`, whose own minified and unminified builds ship without one — its licence
exists only in the package's `LICENSE` file, so the obligation falls on whoever redistributes it.
`daterangepicker.css` is paiku's own omission: its JavaScript sibling in the same directory always
carried a full notice and the stylesheet did not. Both now open with the upstream copyright line
and the MIT permission notice in full.

All image assets in `app/static/img/` now have recorded provenance in
[`app/static/THIRD-PARTY.md`](app/static/THIRD-PARTY.md); the former `bg-sunflowers.jpg` photograph
with unknown origin was replaced in 0.19.0 with original artwork generated for paiku under
`AGPL-3.0-or-later`.

## Pre-Public Checklist

Before switching [`sebastiankruk/paiku`](https://github.com/sebastiankruk/paiku) from private to
public, verify each item below:

- [x] **Hero image provenance settled:** `app/static/img/bg-sunflowers.jpg` replaced with original
      project artwork under `AGPL-3.0-or-later` and tracked by `scripts/check_third_party.py`.
- [x] **Working-tree & dependency scan clean:** `scripts/run_secret_scan.py` (gitleaks 8.30.1),
      `pip-audit -r requirements.txt`, and `npm audit --audit-level=moderate` report zero findings.
- [x] **Clean single-commit history:** published repository starts from a single clean root commit
      with an empty `.gitleaksignore` and zero gitleaks findings.
- [ ] **Live deployment credentials verified:** confirm production `.env` on the live host uses
      production-only secrets (preserving the existing `PAIKU_SECURITY_PASSWORD_SALT` when migrating
      in place so tenant secrets continue to decrypt). SolarEdge OAuth app credentials
      (`PAIKU_SOLAREDGE_CLIENT_ID`, `PAIKU_SOLAREDGE_CLIENT_SECRET`) may be shared with preview
      because SolarEdge does not permit a second free developer account, and still need to be added
      to production `.env` during cutover.
