---
name: paiku-mempalace
description: "Paiku-specific MemPalace indexer and search wrapper strictly isolated to --wing paiku."
license: AGPL-3.0-or-later
---

# Skill: paiku-mempalace

All operations are strictly scoped to `--wing paiku` so Paiku never collides with other projects sharing `~/.mempalace`.

## Commands

| Command | Action |
| --- | --- |
| `make mempalace-status` | Inspect palace status for `--wing paiku` |
| `make mempalace-index` | Run fingerprint-cached scoped mining (`ARGS=--dry-run` or `ARGS=--force`) |
| `.venv/bin/python .agents/skills/paiku-mempalace/scripts/scan_scope.py` | Regenerate `.paiku-mempalace/scope_manifest.json` |
| `.venv/bin/python .agents/skills/paiku-mempalace/scripts/run_mine.py --dry-run` | Verify mining plan without mutating the palace |
| `mempalace search "<keywords>" --wing paiku` | Query Paiku architectural history |

Never run full mining automatically at the end of interactive sessions. Post-session sync is limited to `make knowledge-sync`.
