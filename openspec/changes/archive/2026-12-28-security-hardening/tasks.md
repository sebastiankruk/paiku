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

## 1. Test fixtures for isolation

- [x] 1.1 Create a fixture that builds two tenants, each with a user, a bill and a tariff, using only configuration-supplied values, and verify the fixture yields two disjoint sets of objects with non-overlapping identifiers
- [x] 1.2 Add a helper that logs a test client in as a tenant-A user, and verify an authenticated request succeeds

## 2. Tenant isolation on costs

- [x] 2.1 Add a tenant predicate to the bill read at `app/costs.py:111` and the tariff read at `:224`, returning the not-found response when the row belongs to another tenant, and verify a test asserting tenant B's bill renders 404 for tenant A with no field from that bill in the body
- [x] 2.2 Replace the id-only loads at `app/costs.py:58` and `:167` with a load by id *and* tenant, remove the `_bill.tenant_id = current_user.tenant_id` reassignment on the update path, and verify a test asserting a cross-tenant post changes no row, leaves the row with its original owner, and leaves it visible in its owner's list
- [x] 2.3 Add a tenant predicate to the deletes at `app/costs.py:45` and `:154`, and verify a cross-tenant delete removes no row while a same-tenant delete succeeds
- [x] 2.4 Add a test enumerating identifiers 1..20 and asserting the status code and body are identical for other tenants' identifiers and for identifiers that do not exist, and verify it fails before the fix and passes after
- [x] 2.5 Verify the list queries at `app/costs.py:29`, `:114`, `:142` and `:194` return only the caller's rows, and add an assertion to the cross-tenant test covering each

## 3. Tenant isolation on sync and admin actions

- [x] 3.1 Add an ownership check to `app/tasks.py:14-28` accepting only the caller's own tenant or an administrator, and verify a test asserting a cross-tenant request is refused and schedules nothing
- [x] 3.2 Change the admin action route at `app/admin.py:66-107` so `sync` and `resync` enqueue work and return, and verify with a three-year fixture that the response completes within the configured request budget
- [x] 3.3 Verify no handler reaches `PVStatsSync.sync` or `.run_sync` directly from a request path, by grepping the handlers and confirming the only callers are the CLI and the scheduler loop

## 4. CSRF protection

- [x] 4.1 Add `Flask-WTF` to `requirements.txt` and apply `CSRFProtect` to the application in `app/__init__.py`, with a configurable token lifetime, and verify the application still boots and every page renders
- [x] 4.2 Emit the token field in every template containing a state-changing form, and verify a test that walks all templates for such forms and fails on one missing the field
- [x] 4.3 Verify a state-changing request without a valid token is rejected and the handler body did not run, asserted by patching the data layer and asserting no call
- [x] 4.4 Verify a token submitted after its lifetime is rejected, using a test that issues a token, advances time past the lifetime, and submits it
- [x] 4.5 Add `SESSION_COOKIE_SAMESITE = 'Lax'` and a configurable `SESSION_COOKIE_SECURE` defaulting to on, plus `SESSION_COOKIE_HTTPONLY`, to `configuration/paiku_base.py`, and verify a production-configured session cookie carries `Secure` and `SameSite`

## 5. Method restrictions on destructive actions

- [x] 5.1 Remove `GET` and `DELETE` from the bill and tariff delete routes in `app/costs.py`, keeping `POST` with a token, and verify a `GET` returns method-not-allowed and changes nothing
- [x] 5.2 Change the admin action route to `POST` only, and verify a `GET` on `sync`, `resync`, `disable`, `enable` or `delete` returns method-not-allowed and changes nothing
- [x] 5.3 Update the admin and costs templates to submit the affected forms by `POST`, and verify every destructive action in the UI still works
- [x] 5.4 Add a test that prefetches every destructive-action URL on each page and asserts no data changed, and verify it fails before the fix

## 6. Rate limiting

- [x] 6.1 Add a rate limiter and configure per-address and per-account limits for login, registration and password-reset initiation, with thresholds above ordinary human error rates, and verify a handful of wrong attempts followed by a correct one still succeeds
- [x] 6.2 Make exceeding the limit produce a clear message that does not disclose whether the account exists, and verify the message is identical for an existing account, a non-existent account, and a wrong password
- [x] 6.3 Verify the per-account limit refuses attempts spread across several addresses, and verify the registration limit refuses before any mail is sent
- [x] 6.4 Add a configuration escape for the limits and document it, and verify a local development run can raise them without editing code

## 7. Credential handling

- [x] 7.1 Remove the `is_demo_tenant` short-circuit from `check_password` at `app/models/tenant.py:83-84`, and verify a demonstration tenant rejects every password except its configured one
- [x] 7.2 Read the demonstration login and password from configuration with documented defaults, coordinating with the `purge-secrets-and-add-scanning` change so `app/demo.py` is not edited twice in one pass, and verify no demonstration password literal remains in source outside the example configuration
- [x] 7.3 Change the credentials form at `app/profile.py:256` and `app/templates/profile/service_creds.html:66` to render a stored indicator instead of the decrypted value, treat an empty submission as unchanged, and add an explicit removal control; verify the response contains no decrypted credential and that blank-then-submit preserves the stored credential
- [x] 7.4 Make credential decryption explicit and cached per operation, and verify a test asserting that rendering any page performs no decryption, and that an operation needing one credential twice decrypts once
- [x] 7.5 Replace the `if DEBUG: print(results)` meter dump in `app/ingest/energa/__init__.py:107-108` with a redacting structured log call, and verify no scraper path writes meter readings to standard output with debug logging enabled

## 8. Error pages and proxy trust

- [x] 8.1 Replace the `/errors/<code>` route at `app/__init__.py:141-144` with a fixed mapping of the codes the application returns, and verify an undefined code returns not-found and a code containing path separators is refused
- [x] 8.2 Replace the hardcoded `ProxyFix(x_for=1, x_proto=1, x_host=1)` at `app/__init__.py:50-51` with hop counts read from configuration, defaulting to 1, and verify a forged forwarded client address on a direct request is not trusted while a request through one proxy is
- [x] 8.3 Document in `docs/DEPLOYMENT.md` that the trusted hop count must equal the number of proxies in front of the application, and cross-reference the firewall requirement in `deployment-configuration`
- [x] 8.4 Verify the whole change: the isolation suite, the CSRF suite, the method-restriction suite, the rate-limit suite and the credential-handling suite all pass, and no cross-tenant access is reachable by any handler