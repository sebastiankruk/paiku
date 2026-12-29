---
name: paiku-code-reviewer
description: "Code review persona for paiku covering security, PostgreSQL correctness, performance, readability, and tests."
license: AGPL-3.0-or-later
---

# Skill: paiku-code-reviewer

Review changes across five lenses specific to paiku:
1. **Security & Tenant Isolation**: Mandatory `tenant_id == current_user.tenant_id`, POST-only mutations + CSRF, no decrypted secrets rendered in HTML.
2. **PostgreSQL Correctness**: SQL functions under `setup/db/functions/`, Alembic DAG linearity (`len(revision) <= 32`), `NUMERIC` for money.
3. **Performance**: Zero DB queries in `app/fn.py:render()`, sargable date predicates, composite `(tenant_id, ...)` indexes.
4. **Configuration & Licensing**: Single config surface (`paiku.toml` + `.env`), AGPL headers, `scripts/check_config.py` + `scripts/check_third_party.py`.
5. **Testing**: Real PostgreSQL tests for SQL/routes, Vitest for JS helpers, Playwright for critical UI flows.
