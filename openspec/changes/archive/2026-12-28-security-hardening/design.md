## Context

See proposal.md — Why.

Verified findings, with the exact shape of each:

- `app/costs.py:45` `EnergaBillsModel.query.filter_by(id=bill_id).delete()` and `:154`
  `EnergaTariffModel.query.filter_by(id=bill_id).delete()` — no tenant predicate. The *list* queries
  at `:29`, `:114`, `:142`, `:194` do filter by tenant, so the defect is specifically on the
  single-object paths.
- `app/costs.py:58` and `:167` load by id alone and then set `_bill.tenant_id =
  current_user.tenant_id`. A caller who guesses an id therefore *adopts* another tenant's row rather
  than merely reading it — which also means the original tenant silently loses the row from their
  bill list. This is a data-integrity defect as well as a disclosure one.
- `app/costs.py:111` and `:224` use `.one_or_404()` by id with no tenant filter, so another
  tenant's bill is rendered into a form on request.
- `app/tasks.py:14-28` — `schedule_sync(tenant_uuid)` takes the tenant from the URL path, guarded
  only by `@login_required`. `PVStatsSync.schedule_syncs` then writes a row into `task.sync` for that
  tenant, which the hourly cron picks up and runs.
- No CSRF anywhere: `grep -rn csrf app/templates/` returns nothing; `Flask-WTF` is not in
  `requirements.txt`.
- `app/costs.py:39-45` registers `DELETE` on `/costs/bill/<bill_id>/delete` *and* `GET` on the same
  path. A destructive operation reachable by `GET` is reachable by an `<img>` tag, a prefetch, or a
  link in a chat client, and by definition cannot require a token.
- `app/admin.py:66-107` — the `tenant_action` route takes `sync`, `resync`, `disable`, `enable` and
  `delete` as a path segment on a `GET` route. `resync` runs a full multi-year ingest inside the
  request (`app/admin.py:84`) against uWSGI's `harakiri = 60` (`paiku.ini:20`).
- `app/profile.py:256` reads the `EnergaModel.password` / `SolaredgeModel.api_key` properties, which
  call `decrypt_secret`, and passes them into the template, where
  `app/templates/profile/service_creds.html:66` renders them into `value=`.
- `app/models/tenant.py:83-84`:
  
  ```python
  if ProfileModel.is_demo_tenant(self.tenant_id):
      return True
  ```
  
  returns `True` before the password is compared at all.
- `app/__init__.py:141-144` builds `f'errors/{code}.html'` from a URL segment. Jinja's loader blocks
  traversal, so this cannot read arbitrary files, but it does let a caller probe template names and
  choose the status code of the response.
- `app/__init__.py:50-51` installs `ProxyFix(x_for=1, x_proto=1, x_host=1)` — exactly one trusted
  hop, hardcoded. The deployment moves behind a Cloudflare tunnel in front of nginx
  (`deployment-configuration`), which is two hops, and `X-Forwarded-For` is attacker-controlled when
  the proxy is directly reachable.
- `configuration/paiku_base.py:25` sets `SESSION_COOKIE_NAME` but neither `SESSION_COOKIE_SECURE` nor
  `SESSION_COOKIE_SAMESITE`.

## Goals / Non-Goals

**Goals:**

- No cross-tenant read, write or delete is reachable, and each of them has a test that fails before
  the fix.
- Every state-changing request requires a CSRF token; every destructive action is `POST`-only.
- No response body ever contains a decrypted third-party credential.
- Demo mode cannot be used as a backdoor.
- Authentication endpoints resist automated guessing.

**Non-Goals:**

- Password hashing upgrades. `check_password` uses Werkzeug's default PBKDF2 with 390 000
  iterations (`app/enc.py:28` is a separate use of the same salt) — adequate. Changing the work
  factor is a maintenance task, not a defect.
- A general permission model. paiku has two roles, administrator and tenant user, and adding a third
  is out of scope. This change makes the existing two actually enforced.
- Content-Security-Policy or other response-header hardening. Worth doing, not urgent, and it is a
  separate change.
- Rate limiting on the chart data endpoints, which are authenticated reads rather than
  authentication surfaces.

## Decisions

### Scope the query by session, and let the database enforce it as a backstop

**Chosen**: every tenant-scoped query adds `.filter_by(tenant_id=current_user.tenant_id)` — or the
equivalent predicate for a joined query — and the model-level update and delete paths go through a
single helper that requires both the id and the tenant.

**Alternative considered**: a SQLAlchemy event listener that injects the tenant filter into every
query against a tenant-scoped model.

**Rejected** for now because it is invisible at the call site. A filter that a reader cannot see is a
filter the next contributor deletes without knowing why it was there. The explicit predicate is
also what the tests assert on. If the number of tenant-scoped call sites grows past the point where
they are consistently written, a query filter is the right escalation — recorded as a trigger, not
adopted now.

### Update and delete by id-and-tenant, returning 404 rather than 403

**Chosen**: a request for another tenant's object returns 404, not 403.

**Reasoning**: 403 confirms the identifier exists. Over HTTP, that is an oracle: a caller can
distinguish "no such bill" from "someone else's bill" and enumerate which ids are real. 404 for both
costs nothing, because a legitimate caller has no reason to ask about an object that is not theirs.

### CSRF tokens per session, with `SameSite=Lax` as a second line rather than the only one

**Chosen**: `Flask-WTF`'s `CSRFProtect`, applied app-wide, with `WTF_CSRF_TIME_LIMIT` set, and
`SESSION_COOKIE_SAMESITE = 'Lax'` alongside it.

**Reasoning**: `SameSite=Lax` alone stops the common cross-site POST but not a same-site subdomain,
and it is a browser default that silently changed meaning across browser versions. A token is
explicit, testable, and works regardless of what the browser does. `SameSite` stays because it costs
nothing and defends in depth.

**Note**: `Flask-WTF` is chosen over hand-rolling because the token must be bound to the session, be
compared in constant time, and have an expiry — three places to get wrong by hand.

### Do not render a stored credential; render a placeholder

**Chosen**: the credentials form shows a masked indicator such as "stored" when a credential exists,
and submits an empty value to mean "leave unchanged". A non-empty submitted value replaces the stored
one.

**Alternative considered**: keep rendering the value so the user can see what is stored.

**Rejected**: a page that displays a decrypted third-party API key over HTTPS is a page whose value
is in the browser history, in the DOM, in a screenshot, and in any support capture. Nothing the
application needs requires showing it back.

### Demo mode is a configured credential, not an open door

**Chosen**: delete the `is_demo_tenant` short-circuit in `check_password`. The demo tenant's
credential is set from configuration when the tenant is created, and compared like any other.

**Consequence**: `app/demo.py:23-24` must stop hardcoding `demo`/`demo_paiku`, which the
`purge-secrets-and-add-scanning` change also requires. These two changes must not both edit
`app/demo.py` in the same pass; sequencing is noted in the tasks.

### Destructive actions are `POST`-only

**Chosen**: remove `GET` and `DELETE` from the delete routes and keep `POST`, with a CSRF token.
Remove `GET` from the admin action route and keep `POST`.

**Rejected — keeping `DELETE`**: `DELETE` on an HTML form requires JavaScript to send, and the forms
are server-rendered Bootstrap without that plumbing. `POST` with a token is what the existing forms
already do.

### Move blocking sync off the request path, and treat it as an authorisation fix

**Chosen**: the admin `sync` and `resync` actions and the tenant sync trigger enqueue work into
`task.sync` and return immediately.

**Reasoning**: an admin-only endpoint that blocks a uWSGI worker for minutes is an availability
defect, and `resync` on a three-year history will exceed `harakiri = 60` and be killed
mid-transaction. `app/sync.py:217-268` already runs a loop that picks up scheduled tasks, so the
mechanism exists; the handlers simply bypass it. The scheduling internals belong to
`dashboard-performance`; this change specifies the handler behaviour so the authorisation and
availability fixes can land independently.

### Trust exactly the configured number of proxy hops

**Chosen**: `ProxyFix` is installed with hop counts read from configuration, defaulting to the
current single hop, and documented as *must equal* the number of proxies in front of the app.

**Rejected — trusting the full `X-Forwarded-For` chain** (`x_for=0` semantics): that is correct only
when the app is unreachable except through the proxy. Paiku is being exposed through a Cloudflare
tunnel, so the app should be firewalled to the tunnel and nginx only. This change makes the hop count
explicit and `deployment-configuration` makes the firewall rule that makes it safe.

## Risks / Trade-offs

- **CSRF breaks the scraper and any external client** → the ingest path does not use these endpoints;
  it runs from the CLI and cron. Any integration that posts to `/profile/*` or `/costs/*` must adopt
  the token, which is the correct outcome and is documented as a breaking change.
- **`SameSite=Lax` can break the OAuth-style flows paiku does not have** → paiku has no external
  identity provider, so there is nothing to break. Verified: no `next=` parameter and no external
  redirect targets exist in the handlers.
- **Masked credentials make the form harder to use** — a user cannot confirm what is stored →
  accepted. The alternative is a disclosure that outweighs the convenience, and the form states
  plainly that a stored credential exists and that leaving the field blank keeps it.
- **Rate limiting can lock out a legitimate user on a shared address** → limits are per address
  *and* per account, thresholds are generous for humans (order tens of attempts per interval, not
  single digits), and exceeding the limit produces a clear message rather than a silent failure.
- **Returning 404 for cross-tenant access hides a genuine configuration mistake from an
  administrator** → accepted. An administrator has the admin UI for cross-tenant work, and a 404 in
  a URL-addressed endpoint is ambiguous by design.
- **Removing the demo password bypass breaks a documented demonstration flow** → the demo credential
  becomes configuration, is printed once at tenant creation, and is documented. This is a real
  behaviour change for anyone who relied on `demo`/`demo`.

## Migration Plan

1. Tenant isolation lands first and independently. It is the highest-severity finding and is
   additive SQL predicates, so the risk is a missed call site rather than a behaviour change. The
   cross-tenant test suite is the gate.
2. Credential handling lands second. Masking the form is user-visible but reversible.
3. CSRF and method restrictions land third, because they are the change most likely to need
   follow-up adjustments in templates, and they are easier to debug with the isolation fixes
   already in.
4. Rate limiting lands last, once the endpoints it protects are otherwise sound.
5. Rollback of any group is a redeploy; none of it changes stored data. The one data-visible
   consequence — a bill previously adopted by the wrong tenant — is repaired by an explicit
   migration step, not by rollback.

## Open Questions

None. Every decision above is settled; none changes the specs, the approach, or the task
breakdown.
