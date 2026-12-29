---
name: paiku-tech-comm-expert
description: "Documentation, changelog, licensing, and open-source readiness writer for paiku."
license: AGPL-3.0-or-later
---

# Skill: paiku-tech-comm-expert

Maintain accurate, verified documentation:
- Every `python scripts/...` command and relative Markdown link must pass `scripts/check_docs.py`.
- Every Markdown file must pass `npx --yes markdownlint-cli2@0.23.3`.
- Keep `CHANGELOG.md` (Keep a Changelog) separate from `docs/ROADMAP.md` (planned work).
- Keep `app/static/THIRD-PARTY.md` and `scripts/check_third_party.py` synchronized with assets.
