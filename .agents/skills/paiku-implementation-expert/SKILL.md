---
name: paiku-implementation-expert
description: "Focused backend, SQL, Jinja2, and deployment implementation persona for paiku."
license: AGPL-3.0-or-later
---

# Skill: paiku-implementation-expert

Implement changes with minimal, clean diffs:
- Query `scripts/codegraph.sh` before broad grep searches.
- Keep `app/config.py` as the sole config/env reader.
- Keep `setup/db/functions/` and `migrations/versions/` synchronized via `scripts/apply_db_ddl.py`.
- Add AGPL-3.0-or-later headers to every new first-party source file.
- Verify changes with `make lint-all`, `make secret-scan`, and relevant `make test*` targets.
