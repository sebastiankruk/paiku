## Why

Reading the request handlers for the other changes in this plan surfaced a cluster of defects where
paiku decides who may see and change what based on the *object identifier in the URL* rather than on
who is signed in. `app/costs.py` loads, updates and deletes bills and tariffs with
`filter_by(id=bill_id)` and no tenant predicate — on update it then assigns
`_bill.tenant_id = current_user.tenant_id`, so writing to another tenant's bill silently *moves that
bill into your own tenant*. `app/tasks.py` exposes `GET /tasks/schedule_sync/<tenant_uuid>` behind
nothing but `@login_required`, so any signed-in user can schedule a full multi-year re-ingest for
any tenant. Beyond isolation, the application has no cross-site request forgery protection at all —
`Flask-WTF` is absent from `requirements.txt` and no template emits a CSRF token — while every
destructive action is reachable by `GET`, which needs no token by definition. It renders decrypted
SolarEdge and Energa credentials back into HTML form `value` attributes
(`app/profile.py:256`), and `app/models/tenant.py:83-84` makes `check_password` return `True` for any
password at all when the tenant is a demo tenant, so a hardcoded password in `app/demo.py` is not
merely public but unnecessary. A public multi-tenant application that stores other people's meter
credentials cannot be published as-is.

## What Changes

- Every tenant-scoped read, update and delete gains a mandatory tenant predicate, applied from the
  authenticated session rather than from any request parameter. A request for an object belonging to
  another tenant returns the same not-found response as an object that does not exist, so the
  endpoint does not confirm that the identifier exists.
- The tenant-scoped sync trigger verifies that the requested tenant belongs to the caller, and is no
  longer reachable by `GET`. Long-running sync and resync operations leave the request path
  entirely and are dispatched to the existing scheduled-task mechanism, so a single request cannot
  pin a worker for minutes.
- Cross-site request forgery protection is added for every state-changing request: a per-session
  token validated on all `POST`, `PUT`, `PATCH` and `DELETE`, emitted into every form, and validated
  for any JSON request. Requests that change state and carry no valid token are rejected before any
  handler runs.
- Actions that destroy data are reachable only by methods that require a token. `GET` no longer
  deletes, disables, enables or resynchronises anything.
- Login, registration and password-reset endpoints are rate limited per source address and per
  account, so credentials cannot be brute-forced and registration cannot be used to flood the mail
  queue.
- Decrypted SolarEdge API keys and Energa passwords are never rendered into HTML. The credentials
  form renders a masked placeholder when a credential is stored and submits an empty value to mean
  "unchanged", so a stored secret is readable only through a request that does not return it.
- Demo mode is no longer an authentication bypass. A demo tenant accepts one configured credential
  pair, compared normally; the "any password is accepted" branch is removed.
- The `/errors/<code>` route no longer builds a template path from a URL segment. Error pages are
  rendered from a fixed mapping of the codes the application actually returns.
- Session cookies are issued with `Secure` and `SameSite=Lax`, and the set of trusted proxy hops is
  configuration rather than a hardcoded `x_for=1, x_proto=1, x_host=1`, so the deployment moved
  behind a tunnel is not spoofable by a forged `X-Forwarded-For`.
- The `demo@paiku.eu` address and the `paiku.eu` legal-entity claim are removed from the terms page,
  leaving the operator identity to configuration.

### Breaking

- Requests that change state without a CSRF token are rejected. Any external client, script or
  bookmark that posts to these endpoints must send a token; browser forms are updated in the same
  change. This is intentional: the endpoints are unauthenticated-write surfaces today.
- Destructive endpoints that were reachable by `GET` stop being reachable that way. Direct `GET`
  invocations return 405.
- A demo tenant whose stored password is not the configured demo credential can no longer sign in
  with an arbitrary password.
- Bulk updates that relied on the update handler reassigning `tenant_id` now only affect the
  caller's own rows.

## Capabilities

### New Capabilities

- `tenant-isolation`: no request may read, create, modify or delete an object belonging to another
  tenant, and every tenant-scoped query is scoped by the authenticated session rather than by a
  request parameter.
- `request-protection`: state-changing requests require proof that they originated from the
  application, endpoints that destroy data are not reachable by a method that carries no proof,
  and authentication endpoints resist automated guessing.
- `credential-handling`: stored third-party credentials are never disclosed through a response,
  demo mode does not bypass authentication, and sensitive values do not reach logs or error pages.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **Handlers**: `app/costs.py` (bill and tariff read/update/delete), `app/tasks.py`,
  `app/profile.py`, `app/admin.py`, `app/__init__.py`.
- **Models**: `app/models/tenant.py` (`check_password`), `app/models/service.py` (credential
  properties), `app/enc.py`.
- **Templates**: every form in `app/templates/**` gains a token field.
- **Configuration**: `configuration/paiku_base.py` gains token, rate-limit and trusted-proxy-hops
  settings with safe defaults.
- **Dependencies**: `Flask-WTF` and a rate limiter are added to `requirements.txt`. Both are
  additive; no existing dependency is removed.
- **Boundary with `purge-secrets-and-add-scanning`**: that change removes credentials *from source
  and history*; this change removes them *from responses and logs*. The redaction of scraped meter
  data is split — the literal source removal is there, the runtime disclosure controls are here.
- **Overlap with `dashboard-performance`**: moving admin sync and resync off the request path is
  specified here as an authorisation and availability requirement; that change owns the mechanism
  and the scheduling changes.
