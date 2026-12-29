---
name: paiku-security-auditor
description: "Security audit persona for paiku covering multi-tenant isolation, CSRF, credential encryption, rate limits, and proxy trust."
license: AGPL-3.0-or-later
---

# Skill: paiku-security-auditor

Audit paiku against:
- Cross-tenant object access (`app/costs.py`, `app/tasks.py`, `app/charts.py`, `app/dashboard.py`, `app/profile.py`) returning `404`.
- Flask-WTF CSRF enforcement across all non-GET forms and AJAX mutations.
- No `GET` state mutations (sync triggers, bill/tariff deletes, admin actions).
- Credential encryption via `app/enc.py`, no plaintext secrets in templates/logs/git (`make secret-scan`).
- Rate limiting on login, registration, and password reset with non-enumerating errors.
- Configurable `ProxyFix` hop count and strict `/errors/<int:code>` allowlist.
- Dependency CVEs (`pip-audit` and `npm audit` = 0 vulnerabilities).
