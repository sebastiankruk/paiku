## Why

The deployment is moving behind a Cloudflare Tunnel served as `paiku.kruk.me`, and the application
is not currently written to survive that. `configuration/paiku_base.py:27` declares `PUBLIC_URL` and
nothing in the codebase ever reads it — it is the one setting that would make the deployment's public
identity authoritative, and it is dead. Instead, absolute URLs are derived from the request:
`app/models/tenant.py:96` and `:108` build password-reset and email-confirmation links with
`url_for(..., _external=True)`, which takes the host from the `Host` header. Cloudflare Tunnel does not
send `X-Forwarded-Host` — its `httpHostHeader` origin parameter defaults to empty, meaning the `Host`
header it sends is the *origin service's* host, such as `127.0.0.1:5001` — and `ProxyFix` is
configured with `x_host=1` (`app/__init__.py:51`), so nothing repairs it. The result is that every
password-reset email would contain a link like `http://127.0.0.1:5001/profile/password/reset/<token>`
and be unusable. `app/templates/macros/apexchart.html:10` has the same defect and is worse, because
it breaks the dashboard itself: the chart data URL is built from `{{ request.scheme }}://{{ request.host }}`,
so the browser would be asked to fetch chart data from the origin's loopback address and no chart
would render.

Separately, the committed proxy configuration cannot work as written: `paiku.ini:11` puts the uWSGI
socket at `/run/paiku/paiku.sock` while `setup/nginx/sites-available/paiku.eu:45` proxies to
`unix:/opt/paiku.eu/paiku/paiku.sock`. Six deployment files hardcode `/opt/paiku.eu/paiku` and the
old hostname, including the systemd unit, `paiku.ini`, the crontab and `ingest_measures.sh`. And the
nginx site terminates TLS with a Let's Encrypt certificate for `www.paiku.eu`, which a Cloudflare
Tunnel makes redundant — the tunnel terminates TLS, so the origin should speak plain HTTP and trust
the forwarded scheme, and a site that redirects HTTP to HTTPS will loop when the tunnel forwards
`X-Forwarded-Proto: https`.

## What Changes

- The deployment's public identity becomes configuration. `PUBLIC_URL` stops being dead: it is the
  source for every absolute URL the application generates, including the password-reset and
  confirmation links in email. When it is unset the application falls back to deriving the value from
  the request, so a local run works, and logs a warning that the deployment-specific identity is
  unset.
- The chart data URL becomes root-relative rather than absolute. A relative URL is resolved by the
  browser against the page it is already on, so it cannot be broken by a wrong scheme, a wrong host, a
  missing forwarded header, or an extra proxy hop. This removes a failure mode rather than
  configuring around it.
- The forwarded-header trust depth becomes configuration rather than the hardcoded
  `x_for=1, x_proto=1, x_host=1`, with the value needed for a tunnel-plus-proxy topology documented,
  together with the firewall rule that makes trusting those headers safe.
- Configuration is validated at startup. The application refuses to serve with a missing or
  contradictory setting — an unset `PUBLIC_URL` in a deployment marked as production, a non-absolute
  or non-HTTPS `PUBLIC_URL` behind a TLS-terminating tunnel, a trusted-hop count that does not match
  the documented topology — and says exactly which setting is wrong. A deployment that will not work
  fails at boot with one clear line instead of at first password reset.
- The proxy configuration becomes a template parameterised by hostname, socket path, upstream address
  and certificate paths, with two profiles: direct TLS termination with a certificate, and tunnel
  origin speaking plain HTTP and passing the forwarded scheme through. The committed site is fixed so
  its upstream matches the application's actual socket, and the redirect loop under a tunnel is
  prevented.
- The install location becomes a single documented value substituted into the systemd unit, the uWSGI
  configuration and the crontab at install time, so no committed file carries `/opt/paiku.eu`.
- The Cloudflare Tunnel origin configuration is provided as a committed, documented starting point,
  including the origin parameter that disables chunked transfer encoding, which a WSGI origin server
  needs, and the host header override that makes the origin see the public hostname.
- `install.sh`'s control flow is repaired: it currently prints the opposite of what each branch does
  and exits non-zero after creating the configuration file, so a first-time install never reaches the
  environment or database initialisation and needs a second invocation.
- The Python version gate is made consistent: `setup/install-paiku-env.sh:4-10` refuses unless Python
  resolves to 3.10.0 and then installs Python 3.9, which reached end of life in October 2025.
- Every remaining `paiku.eu` literal is removed or made configurable: the mail sender, the footer and
  terms-page entity, the demonstration tenant's address, and the analytics identifier.
- `PUBLIC_URL` and the new configuration keys are documented with an example for both a tunnel
  deployment and a direct-TLS deployment, and with an explicit statement of what the application
  derives from the request and what it takes from configuration.

## Capabilities

### New Capabilities

- `deployment-configuration`: the deployment's public identity — scheme, host, port — is declared once
  in configuration and is the source for every absolute URL the application emits, and a missing or
  contradictory configuration is refused at startup with a message naming the setting.
- `proxy-compatibility`: the application behaves correctly when TLS is terminated before it, deriving
  no URL from a header a front proxy may not set, and trusting forwarded headers to exactly the
  declared depth.
- `service-topology`: the install path, the application socket, the upstream address and the
  certificate locations are declared once and substituted into the service, application-server, proxy
  and schedule configuration, so no committed file carries a hostname or path specific to one host.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **Configuration**: `configuration/paiku_base.py`, the generated `config.py`, and a new startup
  validation routine.
- **URL generation**: `app/models/tenant.py` (two `_external=True` call sites),
  `app/templates/macros/apexchart.html:10`.
- **Proxy middleware**: `app/__init__.py:50-51`.
- **Deployment files**: `paiku.ini`, `setup/systemd/system/paiku.service`, `setup/crontab`,
  `ingest_measures.sh`, `paiku-cli.sh`, `setup/nginx/sites-available/paiku.eu`,
  `setup/install-paiku.sh`, `setup/install-paiku-env.sh`, `install.sh`,
  `setup/make-paiku-config.sh`, `setup/make-params.sh`.
- **New**: a tunnel origin configuration example, a proxy template and its two profiles, a generated
  service unit template, `docs/DEPLOYMENT.md` extended with the tunnel topology.
- **Documentation**: `README.md` loses its `certbot certonly -d www.paiku.eu` block; the licence
  change in `agpl-compliance-and-docs` covers the footer and terms-page strings.
- **Depends on**: `security-hardening` owns the trusted-hop-count *mechanism* and the cookie
  attributes; this change sets the values for this topology and documents them.
- **Follows**: `dockerize-and-migrate-deployment` supersedes the systemd and nginx artefacts with
  containers, so the templates written here are the ones that get replaced — write them so the
  substitution points are obvious.
