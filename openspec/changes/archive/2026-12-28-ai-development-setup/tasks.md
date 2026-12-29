# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

## 1. Canonical agent layout

- [x] 1.1 Create `.agents/rules/`, `.agents/skills/` and `.agents/workflows/`, and verify the three directories exist
- [x] 1.2 Move the six OpenSpec skills from `.agent/skills/` into `.agents/skills/` with `git mv` so history follows, and verify no skill content was lost by comparing file lists and hashes
- [x] 1.3 Move the six OpenSpec workflows from `.agent/workflows/` into `.agents/workflows/`, and verify the same
- [x] 1.4 Replace `.agent` with a relative symlink to `.agents`, and verify opening any path under `.agent/skills/` yields the canonical file
- [x] 1.5 Replace `.opencode/skills` with a relative symlink to `../.agents/skills` and `.opencode/commands` with a relative symlink to `../.agents/workflows`, and verify the six OpenSpec skills and workflows still resolve
- [x] 1.6 Delete the physical duplicate copies rather than leaving them in place, and verify `git status` shows the expected renames and no duplicated blob remains
- [x] 1.7 Add `.opencode/agents` as a relative symlink to `../.agents/workflows`, and verify it resolves
- [x] 1.8 Write a check that compares inode identity for every artefact reachable from two tool directories, and verify it fails when a physical duplicate is introduced

## 2. Rules and entry point

- [x] 2.1 Write `AGENTS.md` at the repository root as the entry point: layout, how to invoke skills and workflows, the planning workflow, the local gate commands, the release rule, and the knowledge-tool question each tool answers
- [x] 2.2 Write `.agents/rules/paiku-standards.md` with the invariants section: PostgreSQL owns the expensive computation and `setup/db/functions/**` is load-bearing; every tenant-scoped query needs a tenant predicate; shared render helpers must not do database work; planning lives in `openspec/`; conventional commits; two-space indent and 100-column black
- [x] 2.3 Add a separate, clearly labelled section to `.agents/rules/paiku-standards.md` recording the known defects awaiting a change, each naming its owning change: the import-time `dashboard_uuid.csv` open in `configuration/paiku_base.py`, the database call inside `render()` at `app/fn.py:23`, the cost of `pv.f_check_sync` on every dashboard page, the non-sargable cast in `pv.f_in_range`, the inverted `tenant.power` predicate in `energa_bills_estimate.sql` and `f_energa_storage.ddl.sql`, the unspecified `find`-based load order in `setup/init-paiku-db-fv.sh`, schema creation via `DB.create_all()` rather than migrations, and `e3a57ca217d0`'s empty `upgrade()`
- [x] 2.4 Verify every repository-relative path and symbol named in `paiku-standards.md` resolves, and fix any that do not
- [x] 2.5 Add a check that `paiku-standards.md` names no framework, datastore, queue or domain model absent from `requirements.txt` and the dependency manifests, and verify it passes

## 3. Persona skills and workflows

- [x] 3.1 Write the `paiku-code-reviewer` skill covering security, database-correctness, performance, readability and test coverage lenses against this repository's stack, and verify every route, table and function it names resolves
- [x] 3.2 Write the `paiku-security-auditor` skill covering tenant isolation, CSRF, credential handling, template injection and proxy trust, cross-referencing the `security-hardening` specs, and verify its named symbols resolve
- [x] 3.3 Write the `paiku-test-craftsman` skill covering pytest unit, PostgreSQL integration and browser end-to-end layers, asserting wiring rather than counts, and cross-referencing the `test-suite` specs
- [x] 3.4 Write the `paiku-planning-expert`, `paiku-implementation-expert` and `paiku-tech-comm-expert` skills against this repository, and verify none names a technology absent from the dependency manifest
- [x] 3.5 Write the `paiku-ai-tools-harmonizer` skill that updates every persona's current-state and upcoming sections from the changelog and roadmap after a release, and verify it touches only the state blocks
- [x] 3.6 Write the `implementator`, `code-reviewer`, `security-auditor`, `test-automation-wizard`, `tech-comm`, `project-rules`, `pr-finalization`, `sre-expert` and `ai-tools-sync` workflows, each stating its trigger, role and numbered execution steps, and verify each is reachable by name
- [x] 3.7 Add `scripts/check_agent_refs.py` resolving every route, table, SQL function, script and command named in `.agents/**` and `.gemini/**`, and verify it fails on an invented name

## 4. Per-tool fan-out

- [x] 4.1 Symlink `.github/copilot.md` to the canonical rules file, and verify the content matches byte for byte
- [x] 4.2 Symlink `.github/skills` to the canonical skills directory, and verify it resolves
- [x] 4.3 Symlink `.gemini/skills` to the canonical skills directory, and write `.gemini/gems/*.md` persona prompts plus an index gem, one per transferred persona, and verify each resolves to a real skill
- [x] 4.4 Write `.gemini/commands/opsx/*.toml` with a description and a prompt body equivalent to each OpenSpec workflow, and verify each body's first line matches its workflow's
- [x] 4.5 Write `.antigravityrules` naming only paths that exist, including the notes and plan directories, and verify every path it names resolves
- [x] 4.6 Symlink `.claude/skills` to the canonical skills directory, and verify it resolves
- [x] 4.7 Write `.antigravityignore`, `.geminiignore`, `.opencodeignore`, `.ignore` and `.mempalaceignore`, each excluding environment files and un-ignoring the context directory the agent must read
- [x] 4.8 Write `scripts/check_symlinks.py` opening every symlink under the agent-tool directories and failing on an unresolvable one, and verify it reports iqoqo's dangling-link pattern as a failure by testing it against a deliberately broken link
- [x] 4.9 Add `.agents/`, `.agent/`, `.opencode/`, `.gemini/`, `.claude/`, `.context/`, `.github/copilot.md` and `.antigravityignore` to `.markdownlint-cli2.jsonc` with a header comment naming the symlink-duplication reason, and verify markdownlint reports a skill file's findings zero times

## 5. OpenCode configuration

- [x] 5.1 Write `.opencode/opencode.json` with `instructions` pointing at the canonical rules file, `skills.paths` at the canonical skills directory, and the knowledge-tool MCP servers
- [x] 5.2 Add the permission deny-list for `*.env*` reads, edits, globs and the shell commands that dump environment variables or print environment files, and verify each denial actually blocks by attempting it
- [x] 5.3 Write `.agents/mcp_config.json` and the root `.mcp.json` with the same server definitions, and verify they agree
- [x] 5.4 Port `.opencode/plugins/graphify.ts` to inject a graphify reminder before the first shell command when the graph exists, keeping the reminder string free of backticks and command substitution, and verify the reminder appears once and does not alter the command's behaviour
- [x] 5.5 Add the `@opencode-ai/plugin` dev dependency with a `.opencode/.gitignore` covering `node_modules` and the lockfiles, and verify the plugin loads

## 6. Knowledge tool configuration

- [x] 6.1 Write `mempalace.yml` with the project's scan paths, include extensions and exclusions, and an ontology section naming this domain's concepts (tenant, prosumer, tariff period, virtual storage, net-metering deposit, bill period, feed-in balance), and verify `mempalace` accepts it
- [x] 6.2 Write `.paiku-mempalace-scope.yaml` with the project-mode and conversation-mode scopes pointing at `.context/ai-memory/<version>`, and a sensitive-path exclusion list, and verify the resolved scope excludes the notes directory, the archive and any indexer output
- [x] 6.3 Write `.graphifyignore` excluding every version directory under `.context/ai-memory` except the current one, the archive subdirectories and the indexer output directories, and verify only the current version is indexed
- [x] 6.4 Write `.paiku-mykg-scope.yaml` with the version-pinned archive path and the exclusion list, and verify it agrees with the current version
- [x] 6.5 Write `mykg_config.yaml` with the host-agent profile active so extraction routes through the agent rather than a hosted API, and verify myKG reports the profile it resolved
- [x] 6.6 Verify no tool's output directory appears in any other tool's resolved scope, and add that as a check

## 7. Knowledge tool skills and wrappers

- [x] 7.1 Write the `paiku-mempalace` skill with `scan_scope.py`, `run_mine.py` and `get_status.py` wrappers, where `run_mine.py` rejects environment files, key, certificate and credential targets before invoking the tool, and verify a rejected target produces no tool invocation
- [x] 7.2 Write the `paiku-codegraph` skill with an index, sync and status wrapper, and verify indexing this repository produces a queryable symbol graph
- [x] 7.3 Write the `paiku-graphify` skill with scope scanning, semantic extraction, version resolution, index, update and status wrappers, and verify the version is read from the project's version file rather than grepped
- [x] 7.4 Write the `paiku-mykg` skill with scope scanning, index, update, ask and status wrappers, and verify the status wrapper reports a missing index as absent rather than as empty and healthy
- [x] 7.5 Make every wrapper's unavailable-tool path print the missing tool name and the install command rather than a shell error, and verify each by running with the tool removed from the path
- [x] 7.6 Add a check comparing each invocation documented in the rules against what the corresponding wrapper executes, and verify it fails on a divergence

## 8. Makefile and knowledge ladder

- [x] 8.1 Write a `Makefile` with the local gate targets the other changes will fill in, each delegating to a script so the target and continuous integration cannot diverge
- [x] 8.2 Add the three-tier knowledge ladder: a fast target that runs the memory presync then CodeGraph and Graphify in parallel, and a full target adding MemPalace and myKG, with the full target's comment stating its duration and cost
- [x] 8.3 Add the agent-mode output switch so targets print banners for a human and terse output when the agent-mode variable is set, with no change to what the commands do
- [x] 8.4 Add a target that creates the local virtualenv and installs the optional knowledge tools into it, and verify `make lint` and `make test` work without it
- [x] 8.5 Run the fast knowledge target once and verify CodeGraph and Graphify produce a graph for this repository
- [x] 8.6 Add a check grepping for references to the expensive target outside its own documentation, and verify it finds none

## 9. Session archive

- [x] 9.1 Port `scripts/sync_agy_memory.sh` with the 14-rule redaction filter, the automatic-daemon filter, idempotent skip-if-up-to-date and the summary counters, and verify a known transcript containing an environment value is redacted
- [x] 9.2 Port the fail-closed self-check that pipes probe secrets through the filter and refuses to sync if any survives, and verify it exits non-zero and writes nothing when the filter cannot substitute
- [x] 9.3 Verify the self-check precedes the first write by inspecting the exit path, and add it as a check
- [x] 9.4 Make the archive destination `.context/ai-memory/<version>/<session-id>.md` with the version read from the project's version file, and verify the version is read rather than grepped
- [x] 9.5 Verify re-running the archive step leaves an up-to-date destination's modification time unchanged, and that a changed transcript rewrites it
- [x] 9.6 Verify the archive step leaves no temporary file containing unredacted content on any exit path, including a write failure
- [x] 9.7 Verify the archive is absent from every indexer's resolved scope, including via the symlink path, and that only the current version directory is included
- [x] 9.8 Archive one real session per available agent tool to prove the pipeline works end to end, and verify the outputs are redacted and land in the version directory

## 10. Documentation and verification

- [x] 10.1 Document the layout in `AGENTS.md` and in the README's development section, including the rule that a new agent artefact is added in `.agents/` and nowhere else
- [x] 10.2 Document in `docs/CONTRIBUTING.md` that symlinks require developer mode or administrator rights on Windows, as a known setup fact rather than a discovery
- [x] 10.3 Add `.devcontainer/Dockerfile` and template so a contributor can get the toolchain without installing it locally, and verify the devcontainer definition is valid JSON
- [x] 10.4 Verify the whole change: `make` lint and test targets run, the symlink and duplication checks pass, the reference check passes, the markdown lint reports zero duplicate findings, and the fast knowledge target produces a graph