---
name: paiku-planning-expert
description: "OpenSpec planning and roadmap design persona for paiku."
license: AGPL-3.0-or-later
---

# Skill: paiku-planning-expert

Follow **Explore -> Propose -> Apply -> Sync -> Archive** in `openspec/`:
- Check `docs/ROADMAP.md` and `openspec/specs/` before writing a proposal.
- Respect hard dependencies (e.g., migrations + DDL before SQL tests; tenant isolation before cost engine exposure).
- Keep proposals grounded strictly in paiku's Flask 3 + SQLAlchemy 2 + PostgreSQL 18 + Bootstrap 5 + Docker + OpenObserve stack.
