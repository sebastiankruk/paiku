## Why

paiku has the beginnings of an agent setup but in the shape that drifts. `.agent/skills/` and
`.opencode/skills/` hold byte-identical *copies* of the six OpenSpec skills rather than symlinks into
one canonical directory, and `.agent/workflows/` duplicates `.opencode/commands/` again — so there
are two sources of truth, and nothing detects when they diverge. There is no project rules file, so no
agent has been told anything about this codebase: that PostgreSQL owns the expensive logic in
`setup/db/functions/**`, that `app/fn.py:23` runs a database query inside the shared `render()`
helper, that `configuration/paiku_base.py:93-107` raises `FileNotFoundError` on a clean checkout
because it opens a gitignored file at import time, or that the `tenant.power` join predicate in
`app/resources/sql/costs/energa_bills_estimate.sql:22-24` is inverted and silently under-counts. The
knowledge tooling iqoqo relies on is not wired up at all: there is no `mempalace.yml`, no scope file,
no `.graphifyignore`, no CodeGraph database, no `Makefile`, and no `.opencode/opencode.json`.
`.context/ai-memory/` exists and is empty, so the session-archive convention is set up but has never
been populated, and `.caim` points at it. Migrating the iqoqo pattern wholesale would import
FRBR-specific personas and a Next.js/React architecture that does not describe paiku; migrating
nothing leaves a public repository that agents cannot navigate.

## What Changes

- Restructure the agent content into a canonical `.agents/` holding exactly three kinds of file:
  `rules/` (project standards), `skills/` (task-shaped capabilities) and `workflows/` (sub-agent
  definitions). Every other tool directory becomes relative symlinks into it, so there is one copy.
  The existing duplicated copies in `.agent/` and `.opencode/` are removed, not kept in sync.
- Write `AGENTS.md` at the repository root as the entry point every tool reads, plus
  `.agents/rules/paiku-standards.md` as the single always-on ruleset: PostgreSQL owns the expensive
  logic and the SQL functions are load-bearing; every tenant-scoped query needs a tenant predicate;
  `render()` must not do database work; the dashboard's performance characteristics and the specific
  known-defective queries are recorded so they are not re-derived; the commit convention is
  conventional commits; planning lives in `openspec/`.
- Migrate the persona skills that transfer, rewritten for paiku's stack: code review, security audit,
  test authoring, planning, implementation, technical communication, and an AI-tool harmoniser that
  keeps agent context current after a release. Do not migrate the ontology, FRBR, media-catalog,
  growth-marketing or Next.js-specific personas — they describe a different domain and a different
  web stack, and a persona that asserts things about paiku that are untrue is worse than no persona.
- Migrate the workflows that transfer: the six OpenSpec workflows, implementator, code reviewer,
  security auditor, test-automation wizard, technical-communication, project rules, pull-request
  finalization, site-reliability, and an AI-tools-sync workflow.
- Port iqoqo's per-tool fan-out: `.agent` and `.opencode/{agents,skills,commands}` symlink into
  `.agents`; `.github/copilot.md` and `.github/skills` symlink into it; `.gemini/skills` symlinks into
  it and `.gemini/gems/` is populated with the persona prompts; `.gemini/commands/opsx/` holds TOML
  equivalents; `.antigravityrules` is written and `.antigravityignore` added so Antigravity reads the
  same content; `.claude/skills` symlinks in. Every symlink is verified to resolve.
- Add `.opencode/opencode.json` with `instructions` pointing at the rules file, the skills path, the
  knowledge-tool MCP servers, and a permission deny-list for `.env*` and secret-shaped reads.
- Wire MemPalace: `mempalace.yml` with paiku's scan paths and exclusions, a `.paiku-mempalace-scope.yaml`
  enumerating what gets mined, and a `.mempalaceignore`.
- Wire CodeGraph, Graphify and myKG: a `.graphifyignore` that excludes everything under
  `.context/ai-memory` except the current version, a `.paiku-mykg-scope.yaml` pinning the
  version-scoped memory directory, and a `mykg_config.yaml` whose active profile targets the host
  agent rather than a hosted API, so extraction costs no tokens during interactive work.
- Add a `Makefile` whose knowledge targets form the same three-tier ladder iqoqo uses: a fast sync
  of CodeGraph and Graphify that is safe after any commit, a full sync that includes MemPalace and
  myKG and is restricted to release CI, and an explicit prohibition on running the full sync
  automatically.
- Port `scripts/sync_agy_memory.sh`: convert Antigravity and OpenCode session transcripts to Markdown
  under `.context/ai-memory/<version>/`, with a 14-rule secret redaction filter, a fail-closed probe
  that refuses to sync if the redaction is unavailable, and an automated-daemon filter that skips
  transcripts which are the knowledge tools' own extraction conversations.
- Document the whole layout in `AGENTS.md` and in the README's development section, including the
  rule that a symlink fan-out means a new file is added in `.agents/` and nowhere else.

## Capabilities

### New Capabilities

- `ai-agent-configuration`: the project's agent rules, skills and workflows exist once, are reachable
  by every supported agent tool through symlinks, and describe paiku accurately rather than being
  copied from another project.
- `knowledge-tooling`: MemPalace, CodeGraph, Graphify and myKG are configured for this repository
  with committed configuration and scope files, are exposed as commands and an MCP server, and have
  documented cost tiers so the expensive engines are never triggered from an interactive session.
- `session-memory`: agent session transcripts are archived into a version-scoped directory with
  secrets redacted, with a documented naming convention, and with the archive excluded from version
  control and from every indexer's input.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **Layout**: `.agents/` created; `.agent/`, `.opencode/agents`, `.opencode/skills`,
  `.opencode/commands`, `.github/copilot.md`, `.github/skills`, `.gemini/skills`, `.claude/skills`
  become symlinks. Existing duplicated skill copies are deleted.
- **New**: `AGENTS.md`, `.agents/rules/paiku-standards.md`, `.agents/skills/**`,
  `.agents/workflows/**`, `.gemini/gems/**`, `.antigravityrules`, `.antigravityignore`,
  `.geminiignore`, `.opencodeignore`, `.ignore`, `.mcp.json`, `.agents/mcp_config.json`,
  `.opencode/opencode.json`, `.opencode/plugins/graphify.ts`, `mempalace.yml`,
  `.paiku-mempalace-scope.yaml`, `.mempalaceignore`, `.graphifyignore`, `.paiku-mykg-scope.yaml`,
  `mykg_config.yaml`, `Makefile`, `scripts/sync_agy_memory.sh` and its skill wrappers,
  `.devcontainer/`.
- **Runtime state, gitignored**: `.codegraph/`, `graphify-out/`, `.paiku-mempalace/`,
  `.paiku-mykg/`, `mykg_sessions/`.
- **Tool availability**: `mempalace` and `codegraph` are installed globally on this machine;
  `graphify` and `mykg` exist only inside iqoqo's virtualenv, so paiku needs its own `.venv` and the
  targets must degrade with a clear message rather than a shell error when a tool is absent.
- **Depends on**: `agpl-compliance-and-docs` for the README section this change extends and for the
  licence headers the new files need; `purge-secrets-and-add-scanning` for the corrected
  `.context/.gitignore` and the gitleaks allowlist that will otherwise flag the vendored transcripts.
