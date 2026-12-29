## Context

See proposal.md — Why. The evidence, and what the tunnel actually does:

**`PUBLIC_URL` is declared and never read.**

```python
# configuration/paiku_base.py:27
PUBLIC_URL = "http://localhost:5000/"
```

`grep -rn PUBLIC_URL` over the whole tree returns exactly one hit: the declaration.

**Two absolute-URL sites depend on the `Host` header.**

```python
# app/models/tenant.py:96
reset_url = url_for('profile.complete_reset_password', token=token, _external=True)
# app/models/tenant.py:108
confirm_url = url_for('profile.confirm_email', token=token, _external=True)
```

Flask's `_external=True` builds from `request.host` and `request.scheme`. With `ProxyFix(x_host=1)`
that value is whatever the last `X-Forwarded-Host` says — and Cloudflare Tunnel does not send that
header. From Cloudflare's origin-parameters reference:

> **httpHostHeader** — Default `""` — Sets the HTTP `Host` header on requests sent to the local
> service.

and `X-Forwarded-Host` is not among the origin parameters at all. So with the default configuration a
tunnel pointed at `http://127.0.0.1:5001` sends `Host: 127.0.0.1:5001`, and the reset link in the
email is `http://127.0.0.1:5001/profile/password/reset/<token>`.

**The same defect breaks the dashboard.**

```jinja
{# app/templates/macros/apexchart.html:10 #}
var url = '{{ request.scheme }}://{{ request.host }}/charts/{{ chart_name }}/...';
```

This one is not in an email — it is JavaScript in the page, evaluated by the reader's browser. A wrong
value here means the chart request goes somewhere the browser cannot reach, and no chart renders.

**The committed proxy cannot connect to the application.**

```text
paiku.ini:11                                        socket = /run/paiku/paiku.sock
setup/nginx/sites-available/paiku.eu:45   uwsgi_pass unix:/opt/paiku.eu/paiku/paiku.sock;
```

Different paths. `paiku.ini:15` also opens `http = 127.0.0.1:5001`, and the nginx site carries a
commented-out `proxy_pass http://127.0.0.1:5000` fallback at lines 47-53 — on port 5000, not 5001.
Since the production deployment demonstrably works, the running configuration is neither of the
committed ones, which means the repository does not describe the system that is actually running.

**Six files hardcode `/opt/paiku.eu/paiku`**: `setup/systemd/system/paiku.service:9-11`,
`paiku.ini:2,5`, `setup/nginx/sites-available/paiku.eu:45`, `setup/crontab:2`,
`ingest_measures.sh:3`, and `README.md:37,41-42` (the certbot commands).

**`install.sh` cannot complete an install.** Its branches print the opposite of what they do
(lines 5-9, 12-17) and it calls `exit 1` at line 14 after writing `config.py`, so
`setup/install-paiku.sh` and `setup/init-paiku.sh` never run on a first invocation.

**The Python version gate contradicts itself.** `setup/install-paiku-env.sh:4-10` sorts `3.9` against
`3.10.0` and refuses unless Python is exactly 3.10.0; line 20 then runs
`virtualenv -p python3.9 .env`. Python 3.9 reached end of life in October 2025.

**One origin parameter is specifically needed here.** From the same reference:

> **disableChunkedEncoding** — Default `false` — ... This is useful when you're running a Web Server
> Gateway Interface (WSGI) server.

## Goals / Non-Goals

**Goals:**

- A deployment at `paiku.kruk.me` behind a Cloudflare Tunnel produces working password-reset links,
  working confirmation links and working charts, with no per-request configuration.
- The repository contains no hostname, install path or certificate path specific to one machine.
- A configuration that would produce a broken deployment is refused at startup with a message naming
  the setting, not discovered at the first password reset.
- The direct-TLS deployment keeps working, so the tunnel is an addition rather than a replacement.

**Non-Goals:**

- Containerisation. `dockerize-and-migrate-deployment` replaces the systemd unit, the nginx site and
  the install scripts with containers. This change makes what exists configurable and fixes the
  topology mistakes in it; that change changes what it is.
- Terminating TLS in the application or adding certificate automation. The tunnel does it.
- Adding Cloudflare Access in front of paiku. Worth considering, out of scope.
- Upgrading Flask to 3.x. Flask's `TRUSTED_HOSTS` would give host validation for free, but
  Bootstrap-Flask and Flask-Session compatibility needs its own change; the hop count and the
  `PUBLIC_URL` approach work on Flask 2.3 and are needed regardless.
- Upgrading Python past 3.11. Target 3.11 (supported, and what the container base image will use);
  anything newer is a later decision.

## Decisions

### Make `PUBLIC_URL` the source of absolute URLs, and never fall back silently

**Chosen**: a helper builds external URLs from `PUBLIC_URL` when it is set. When it is unset, the helper
derives the value from the request as it does today, so a local run and a tunnel run with an unset
variable both still work, and logs a warning naming the setting.

**Alternative considered — reject startup when `PUBLIC_URL` is unset** in a production-marked
deployment.

**Rejected as the *only* behaviour**, because the derive-from-request fallback is what makes a fresh
clone runnable with zero configuration, and that is worth keeping. Combined with the validation in the
next decision, the unsafe case is still refused.

### Make the chart URL relative, not merely correct

**Chosen**: `macros/apexchart.html` emits `/charts/<name>/<begin>/<end>` — no scheme, no host.

**Reasoning**: the chart request is always to the same origin as the page that requested it. Encoding
that as an absolute URL creates a way for the request to be wrong, and then the work is proving it is
not wrong. A relative URL cannot be wrong. This also removes the dependency on `request.scheme` and
`request.host` entirely from the frontend, which is worth more than the explicitness lost.

**Kept absolute only where it is genuinely external**: the two email links, which are read in a mail
client that has no page context.

### Validate configuration at startup, and refuse the specific broken combinations

**Chosen**: a validation routine run during application creation that checks, and reports by setting
name:

| Check | Why |
| --- | --- |
| required settings present | a missing database URI is an import-time crash with a stack trace |
| `PUBLIC_URL` absolute, and `https` when the deployment is marked TLS-terminated | `http://` public URL behind a TLS-terminating tunnel produces mixed-content and downgrade |
| `PUBLIC_URL` has no trailing path and no trailing slash | `//profile/...` in an email link |
| trusted hop count equals the declared topology | trusting the wrong depth either loses the real client address or accepts a forged one |
| production marker implies debug off | `setup/make-paiku-config.sh:10` hardcodes `DEBUG = True` into the *generated production* config |

**Reasoning**: the value of a startup check is that it converts a failure that would otherwise appear
in front of a user — a dead link in an email, a chart that never renders — into a failure that appears
in a log at boot with the setting's name in it. The `DEBUG = True` finding is included because it is
the same class of defect and is one line.

### Template the proxy configuration, with two explicit profiles, and fix the socket path

**Chosen**: a proxy template with a small substitution set, rendered at install time. Profiles:

- `direct-tls`: HTTPS server on 443 with certificate paths, HTTP server that redirects to HTTPS.
- `tunnel-origin`: HTTP server on 80, no certificate, no redirect, upstream the application's socket,
  and `X-Forwarded-Proto` passed through unchanged.

**The redirect loop is the specific trap.** Under a tunnel, the client request arrives at the origin
with `X-Forwarded-Proto: https` while the origin connection is plain HTTP. An HTTP-to-HTTPS redirect
server evaluated against the *connection* scheme sees `http` and redirects to `https://` — which
returns to Cloudflare, which forwards again. The `tunnel-origin` profile therefore has no redirect at
all and lets the tunnel own the scheme.

**The socket path mismatch is fixed by making one value feed both.** The template takes the socket
path once and writes it into both the proxy upstream and the application-server configuration, so they
cannot disagree again.

### Document the tunnel origin configuration, including the two non-obvious parameters

**Chosen**: a committed example tunnel configuration file with `httpHostHeader` set to the public
hostname and `disableChunkedEncoding: true`, each with a comment stating why.

**Reasoning**:

- `httpHostHeader` — sets the `Host` the origin sees. With `PUBLIC_URL` authoritative and the chart URL
  relative, this is belt-and-braces rather than load-bearing, but it makes the origin's logs readable
  and protects any future code that does read `request.host`.
- `disableChunkedEncoding` — cloudflared uses chunked transfer encoding for HTTP/1.1 origins by
  default, and Cloudflare's own documentation names WSGI servers as the case this exists for. uWSGI is
  a WSGI server.

### Keep the systemd unit, but generate it

**Chosen**: keep the bare-metal path working and generate `paiku.service`, `paiku.ini` and the
crontab from templates with the install path substituted at install time.

**Reasoning**: the alternative — deleting the bare-metal path — throws away a deployment that works.
The alternative — leaving it committed with `/opt/paiku.eu` — is the current defect. Generating it costs
one substitution step and removes every machine-specific literal from version control.

### Fix `install.sh` and the Python gate in this change, not later

**Chosen**: repair the control flow and make the gate state a single supported version, 3.11.

**Reasoning**: these are the first thing a new contributor or a new machine runs. A first-run that
exits non-zero having done half the work is worse than a missing feature, and it is four lines.

### Do not add `SERVER_NAME`, and do not rely on Flask host validation

**Chosen**: no `SERVER_NAME`.

**Reasoning**: Flask's `SERVER_NAME` both changes external-URL generation and — from 2.3 — enables
host matching, which makes a host header the user has not configured produce a 400. Under a tunnel,
where the `Host` header is set by the tunnel's configuration and not by the application owner, that
turns a cosmetic misconfiguration into an outage. `PUBLIC_URL` plus relative URLs achieves the goal
without depending on a header reaching the application intact.

**Recorded trade-off**: with `PUBLIC_URL` set, a forged `Host` header cannot poison an email link,
because the link is not built from it. That is the actual threat, and it is closed.

## Risks / Trade-offs

- **`PUBLIC_URL` becomes a security-relevant setting**: set wrongly, every reset email in the system
  goes to the wrong place → it is validated at startup, it is listed in the example configuration, and
  `setup/make-params.sh` prompts for it rather than defaulting it silently.
- **The tunnel profile has no redirect, so a direct HTTP request to the origin is not upgraded** →
  correct for a tunnel, and a firewall rule restricting the origin to the tunnel is required and
  documented. That rule is also what makes trusting the forwarded headers safe.
- **Removing every `paiku.eu` literal loses the `terms_and_conditions.html` legal-entity text** →
  replaced by configuration, with an explicit placeholder when unset, per
  `agpl-compliance-and-docs`.
- **Moving to Python 3.11 may break a pinned dependency** → `psycopg2-binary==2.9.3`, `Pillow==12.2.0`,
  `Flask-Session>=0.4.0` and `mechanize==0.4.10` are the candidates. Verified by installing the
  requirements file on 3.11 as a task before anything is deployed on it; if one fails, the pin is
  raised in the same change rather than reverting to an end-of-life interpreter.
- **`install.sh` becoming functional means a first run now really does create a database** → that is
  the documented intent; the idempotency markers already in place (`.paiku.installed`,
  `.paiku.initied`) are verified to still short-circuit a second run.

## Migration Plan

1. Land the configuration keys, the validation routine and the external-URL helper with
   `PUBLIC_URL` still unset. Nothing changes for the running deployment; it logs the warning.
2. Land the relative chart URL. This is independently safe and fixes the dashboard under any proxy.
3. Deploy the validation routine with `PUBLIC_URL` set to the current public origin
   (`https://paiku.kruk.me`), and confirm boot is clean.
4. Add the firewall rule restricting the origin's HTTP port to the tunnel, then stand up the tunnel on
   a test hostname and verify reset email, confirmation email and both charts before switching the
   public hostname.
5. Switch the public hostname. Nothing in the application changes at this step, which is the point of
   having done steps 1–4 first.
6. Land the templates and the fixed install script. These change no running component until the next
   install.
7. Remove the old hostname from the proxy, the systemd unit and the crontab.
8. Rollback of steps 2–5 is reverting the hostname in the tunnel's dashboard; no data or schema is
   involved anywhere in this change.

## Open Questions

None. The four decisions that could reasonably have gone another way — the URL derivation fallback,
the relative chart URL, refusing startup on contradictory configuration, and not using `SERVER_NAME` —
are all settled above, and none of them changes the specs or the task breakdown.
