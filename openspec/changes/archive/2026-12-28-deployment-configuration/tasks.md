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

## 1. Make `PUBLIC_URL` authoritative

- [x] 1.1 Add an external-URL helper in `app/fn.py` that builds absolute URLs from `PUBLIC_URL` when set, normalising away any trailing slash and rejecting a value carrying a path, and verify `https://host/` and `https://host` both produce a single-slash link
- [x] 1.2 Route `app/models/tenant.py:96` and `:108` through the helper instead of `url_for(..., _external=True)`, and verify a reset email and a confirmation email sent with `PUBLIC_URL=https://paiku.kruk.me` both contain links beginning `https://paiku.kruk.me` with no loopback address and no local port
- [x] 1.3 Make the helper fall back to request-derived values when `PUBLIC_URL` is unset and log a warning naming the setting, and verify the warning appears on a run with the setting absent and no warning appears when it is set
- [x] 1.4 Add a test sending a reset email with a forged `Host` header and verifying the link uses the configured public URL, not the forged value

## 2. Make browser-issued URLs relative

- [x] 2.1 Change `app/templates/macros/apexchart.html:10` to emit a root-relative `/charts/<name>/<begin>/<end>` path with no scheme and no host, and verify the rendered page contains no absolute chart URL
- [x] 2.2 Verify both chart endpoints still load through the macro by rendering a page and asserting the relative URL resolves, for the dashboard and the storage page
- [x] 2.3 Verify no other template assembles a URL from `request.scheme` or `request.host`, by grepping the templates and fixing any hit

## 3. Forwarded-header trust and startup validation

- [x] 3.1 Add `PAIKU_TRUSTED_PROXY_HOPS`, `PAIKU_DECLARED_PROXY_COUNT` and `PAIKU_DEPLOYMENT_MODE` to `configuration/paiku_base.py` with defaults matching the current single-proxy topology, and verify the values are readable
- [x] 3.2 Replace the hardcoded `ProxyFix(x_for=1, x_proto=1, x_host=1)` at `app/__init__.py:50-51` with hop counts read from configuration, and verify a request through one proxy is trusted while a forged forwarded client address on a direct request is not
- [x] 3.3 Write a configuration validation routine run during application creation that checks required settings are present, `PUBLIC_URL` is absolute and carries no path, `PUBLIC_URL` is HTTPS when the deployment mode declares TLS is terminated before the application, trusted hops equal the declared proxy count, and debug is off in a production-marked deployment
- [x] 3.4 Make the routine fail startup with a message naming the setting and the rule it broke, and verify each of the five failure cases produces its own distinct message naming the right setting
- [x] 3.5 Verify a valid configuration starts cleanly and logs no configuration warning
- [x] 3.6 Remove the hardcoded `DEBUG = True` from `setup/make-paiku-config.sh:10` so the generated production configuration is not in debug mode, and verify the generated file does not set debug

## 4. Proxy templates

- [x] 4.1 Write a proxy template taking hostname, listen port, upstream address, socket path and certificate paths as substitutions, and verify rendering it with both a port upstream and a socket upstream produces valid configuration for each
- [x] 4.2 Write the `direct-tls` profile: HTTPS server with certificate directives and an HTTP server redirecting to HTTPS, and verify both directives are present and the redirect targets the configured hostname
- [x] 4.3 Write the `tunnel-origin` profile: plain HTTP server, no certificate directive, no redirect, forwarded scheme passed through unchanged, and verify `grep` finds no certificate or redirect directive
- [x] 4.4 Declare the socket path once and feed it into both the application-server configuration and the proxy upstream, then write a check that compares them and fails when they differ, and verify the check catches a deliberate mismatch
- [x] 4.5 Write a check that follows redirects against a simulated TLS-terminating tunnel and asserts the chain terminates, and verify it fails on the direct-TLS profile placed behind the simulated tunnel, reproducing the loop

## 5. Tunnel origin configuration

- [x] 5.1 Write a committed example tunnel origin configuration setting `httpHostHeader` to the public hostname and `disableChunkedEncoding` to true, each with a comment stating why, and verify the check for this requirement passes
- [x] 5.2 Add the firewall rule restricting the origin's port to the tunnel to `docs/DEPLOYMENT.md`, and verify the rule names the port and the source
- [x] 5.3 Document in `docs/DEPLOYMENT.md` why chunked transfer encoding is disabled for a WSGI origin, citing the origin-parameter reference in a comment

## 6. Service, application-server and schedule templates

- [x] 6.1 Turn `setup/systemd/system/paiku.service` into a template with the install path and interpreter path substituted, and verify the rendered unit starts the application server with the substituted paths
- [x] 6.2 Turn `paiku.ini` into a template with the install path, interpreter, socket path, log path and upstream port substituted, and verify the rendered configuration's socket path matches the rendered proxy's upstream
- [x] 6.3 Turn `setup/crontab` into a template using the substituted install path, and verify the rendered entry invokes the schedule script from that path
- [x] 6.4 Add `setup/make-topology.sh` that reads the declared location, socket path, upstream address, certificate paths and topology profile, renders every template, and verifies the rendered artefacts agree with each other
- [x] 6.5 Add `scripts/check_host_independence.py` asserting no committed deployment artefact contains a machine-specific install path or the retired public hostname, and verify it fails on both a planted path and a planted hostname
- [x] 6.6 Verify two renderings at different install locations differ only in the substituted values, and that the substitution set is the only difference

## 7. Remove remaining hostname literals

- [x] 7.1 Move `MAIL_DEFAULT_SENDER` in `configuration/paiku_base.py:61` to configuration, and verify a deployment can set an arbitrary sender with no source edit
- [x] 7.2 Move the analytics identifier in `app/templates/_i/base.html:5-12` to configuration defaulting to empty, and verify an unconfigured deployment emits no analytics snippet
- [x] 7.3 Remove the demonstration tenant's address from `app/demo.py:23` in favour of configuration, coordinating with `security-hardening` so the file is not edited twice in one pass
- [x] 7.4 Remove the `certbot certonly -d www.paiku.eu` and nginx site instructions from `README.md`, replacing them with a pointer to `docs/DEPLOYMENT.md`, and verify the retired hostname no longer appears in the README
- [x] 7.5 Add the retired hostname to the host-independence check's forbidden list so its return is a test failure

## 8. Repair the install procedure

- [x] 8.1 Fix the control flow in `install.sh` so each branch performs the step it describes, and verify a clean run reaches environment and database initialisation
- [x] 8.2 Remove the unconditional `exit 1` after writing the configuration, and verify a clean run exits zero having completed every step
- [x] 8.3 Verify the idempotency markers `.paiku.installed` and `.paiku.initied` still short-circuit a second run, and verify a second run exits zero without recreating anything
- [x] 8.4 Verify a failing step exits non-zero, names the step, and does not record later steps as complete
- [x] 8.5 Fix `setup/install-paiku-env.sh` so the version gate and the installed version are the same declared version, moving to 3.11, and verify by reading both from the script
- [x] 8.6 Install `requirements.txt` on Python 3.11 and raise any pin that fails, and verify a clean install succeeds
- [x] 8.7 Make the gate report the required version and stop when it is unavailable, rather than installing a different one, and verify both branches

## 9. Documentation and verification

- [x] 9.1 Write the tunnel deployment example in `docs/DEPLOYMENT.md` with the public URL, proxy count, trusted depth and firewall rule as a complete copy-pasteable set
- [x] 9.2 Write the direct-TLS deployment example alongside it and state which values differ
- [x] 9.3 Document which values the application derives from the request and which it takes from configuration, and verify every statement matches the code
- [x] 9.4 Add a check comparing every configuration key named in the documentation against the keys the application reads, and verify it fails on a documented key that does not exist
- [x] 9.5 Verify the whole change end to end: render both proxy profiles, generate the service, application-server and schedule artefacts twice at different locations, confirm the host-independence and socket-agreement checks pass, start the application with a valid configuration, and confirm a reset email, a confirmation email and both charts render through a simulated tunnel with no forwarded-host header