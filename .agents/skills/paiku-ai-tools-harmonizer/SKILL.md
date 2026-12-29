---
name: paiku-ai-tools-harmonizer
description: "Keeps AGENTS.md, .agents/ rules/skills/workflows, and Gemini/OpenCode/GitHub symlinks aligned after releases."
license: AGPL-3.0-or-later
---

# Skill: paiku-ai-tools-harmonizer

After each milestone release:
1. Run `python scripts/check_symlinks.py`.
2. Update version references and current-state blocks from `CHANGELOG.md` and `docs/ROADMAP.md`.
3. Sync `openspec/` with Obsidian via `scripts/sync_openspec_dropbox.sh`.
4. Run `make knowledge-sync` (fast CodeGraph + session transcript sync; never automatic full MemPalace mine).
