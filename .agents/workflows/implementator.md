# Workflow: Implementator

Role: `paiku-implementation-expert`.

1. Read the active OpenSpec change under `openspec/changes/<name>/` and `.agents/rules/paiku-standards.md`.
2. Navigate symbols using `scripts/codegraph.sh` (`query`, `node`, `impact`).
3. Implement backend/SQL/template/script edits with AGPL-3.0-or-later headers.
4. Run `make lint-all`, `make secret-scan`, and targeted `make test*`.
5. Update `tasks.md` checkboxes and commit using Conventional Commits.
