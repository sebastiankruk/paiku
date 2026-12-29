## Context

See proposal.md — Why.

What exists today in the paiku working tree:

```text
.agent/skills/openspec-{apply-change,archive-change,explore,propose,sync-specs,update-change}/
.agent/workflows/opsx-{apply,archive,explore,propose,sync,update}.md
.opencode/skills/openspec-{...same six...}/
.opencode/commands/opsx-{apply,archive,explore,propose,sync,update}.md
.context/.gitgnire          <- misspelled, content "*"
.context/ai-memory/         <- empty
.context/notes -> ~/Dropbox/paiku          <- a symlink to the operator's notes
.caim -> .context/ai-memory
openspec/config.yaml        <- schema: spec-driven, all sections commented out
```

`diff -r .agent/skills .opencode/skills` reports the two trees as identical *today*. They are copies,
not links, so the first edit to one of them is invisible to the other, and nothing in CI notices.

The iqoqo layout, which is the pattern being ported:

```text
.agents/                    canonical: rules/, skills/, workflows/, mcp_config.json
.agent          -> .agents
.opencode/agents   -> ../.agents/workflows
.opencode/skills   -> ../.agents/skills
.opencode/commands -> ../.agents/workflows
.opencode/opencode.json       instructions + skills.paths + mcp + permission deny-list
.opencode/plugins/graphify.ts opencode V2 plugin, injects a graphify reminder before the first bash call
.github/copilot.md -> ../.agents/rules/iqoqo-standards.md
.github/skills     -> ../.agents/skills
.gemini/skills     -> ../.agents/skills
.gemini/gems/*.md            11 persona prompts, one per transferred persona
.gemini/commands/opsx/*.toml TOML equivalents of the opsx workflows
.antigravityrules            initialisation directive for the Antigravity IDE
.antigravityignore .geminiignore .opencodeignore .ignore .mempalaceignore .graphifyignore
mempalace.yml .iqoqo-mempalace-scope.yaml .iqoqo-mykg-scope.yaml mykg_config.yaml
```

Two traps iqoqo has, which this design avoids:

1. **Dangling symlinks.** `find . -xtype l` in iqoqo reports `.opencode/commands/opsx-*.md` (six),
   `.github/prompts/opsx-*.prompt.md` (six), `.agent/github` and `.claude/skills/mykg` — leftovers
   from a rename. `lstat` on the link succeeds; opening the target does not. The verification step
   below opens every link, not just lists it.
2. **Symlinked markdown linted once per link.** iqoqo needed
   `.markdownlint-cli2.jsonc` to exclude `.agents/`, `.gemini/`, `.opencode/` and `.agent/`
   precisely because markdownlint matches on the path it walks, which is the symlink path — the same
   finding would otherwise be reported four or five times.

The tool situation on this machine:

| Tool | Location | Note |
| --- | --- | --- |
| `mempalace` | `~/.local/bin/mempalace` | global, available |
| `codegraph` | nvm global bin | global, available |
| `graphify` | only `iqoqo/.venv/bin/graphify` | needs a paiku venv |
| `mykg` | only `iqoqo/.venv/bin/mykg` | needs a paiku venv |
| `agy` | `~/.local/bin/agy` | Antigravity CLI, available |
| `openspec` | nvm global bin | available |

The knowledge ladder, and the reason for it, in iqoqo's own Makefile:

```text
make knowledge-sync       # memory-presync + codegraph-sync + graphify-update.  <45s, 0 tokens.
make knowledge-sync-full  # the above + mempalace-index + mykg-update.  15-60 min, ~$4.36.
```

and the rule that enforces it: *"NEVER automatically invoke `make knowledge-sync-full`,
`make mempalace-index`, or `make mykg-update` during interactive sessions or in automated agent
hooks. Full sync is reserved for scheduled release CI or manual execution."*

## Goals / Non-Goals

**Goals:**

- One copy of every agent artefact, reachable by every tool.
- A ruleset that tells an agent the things about paiku that are expensive to rediscover — especially
  the database, because that is where the cost and the defects live.
- Knowledge tooling available with committed configuration, and a documented cost boundary so the
  expensive engines never fire during interactive work.
- Session archives that are useful and cannot leak a credential.

**Non-Goals:**

- Porting the FRBR ontology, the media-library domain model, the Next.js/React frontend conventions,
  the UX auditor or the growth strategist. They describe iqoqo. A persona that gives an agent
  confident, wrong instructions about paiku is a defect.
- Running the expensive knowledge engines during this change's implementation. Only configuration
  and the cheap engines are exercised; a full sync is a release-CI activity.
- Making `graphify` or `mykg` a hard dependency. They are absent on this machine outside iqoqo's
  virtualenv, and a rule that says "run graphify" when graphify is not installed produces a broken
  instruction rather than a useful one. Every target degrades with a named message.
- An `.opencodeignore`-style deep audit of what each tool should be able to read. The ignore files are
  written; their completeness is a maintenance task.

## Decisions

### Canonical `.agents/`, everything else is a symlink — and the link resolution is tested

**Chosen**: `.agents/{rules,skills,workflows}` holds the content. `.agent`, `.opencode/agents`,
`.opencode/skills`, `.opencode/commands`, `.github/copilot.md`, `.github/skills`, `.gemini/skills`,
`.claude/skills` are relative symlinks. A test opens every symlink and asserts it resolves.

**Alternative considered**: keep the physical copies per tool.

**Rejected** because that is the state paiku is in now, and it is the reason the two trees can diverge
silently. This is the single most important structural decision in the change.

**Why relative symlinks and not absolute**: iqoqo's dangling links are all relative and broke during
a directory rename. A relative link keeps working if the repository is moved or cloned elsewhere; an
absolute one silently points at the original checkout on the machine that created it.

**Why the resolution test**: `find -xtype l` is the check iqoqo needed and did not have. A link whose
target is missing is not reported as broken by `ls -l`, and nothing else notices.

### Rules file is `paiku-standards.md`, not a copy of `iqoqo-standards.md`

**Chosen**: a ruleset written for paiku, structured like iqoqo's — a knowledge-tool directive per
tool, then project rules grouped by concern, each rule a single bullet with a bolded label and the
reason it exists.

**Content that earns its place**, because each cost real time to rediscover:

- `configuration/paiku_base.py:93-107` opens `configuration/dashboard_uuid.csv` at *import* time, and
  that file is gitignored — so a clean checkout raises `FileNotFoundError` before the app starts. An
  agent that has not been told this will file it as a new bug.
- `app/fn.py:23` calls `ProfileModel.is_demo_tenant()` inside the shared `render()` helper, so every
  rendered page in the application costs one extra database query.
- `pv.f_check_sync` (`setup/db/functions/pv/f_check_sync.ddl.sql`) is the most expensive object in the
  database and is called on every dashboard page load; it is invoked for two booleans.
- `pv.f_in_range` casts the column to `date` (`f_in_range.ddl.sql:7-8`), which makes every predicate
  through it non-sargable.
- `app/resources/sql/costs/energa_bills_estimate.sql:22-24` inverts the `tenant.power` validity
  predicate, so `vstorage_coef` is usually `NULL` and the aggregate under-counts.
- `setup/init-paiku-db-fv.sh` applies `setup/db/**` with `find`, so load order is unspecified and
  several DDL files fail on a clean run.
- The PostgreSQL schema is created by `DB.create_all()` at `app/__init__.py:98`, not by migrations,
  so a new table appears in production without appearing in `migrations/versions/`.
- `pv.energy_storage_daily` has no migration at all — `e3a57ca217d0`'s `upgrade()` is `pass`.

**Alternative considered**: symlinking the rules file to iqoqo's.

**Rejected**: it names FRBR, Next.js, Redis, Celery and a two-tier web architecture. None of that is
paiku, and an agent that reads a correct-but-foreign ruleset behaves worse than one that reads none.

### Write the rules, but do not run the expensive engines interactively

**Chosen**: the `Makefile` reproduces iqoqo's three-tier ladder verbatim in shape, and the rules file
reproduces the prohibition in the same words. Configuration and the cheap engines (CodeGraph,
Graphify) are exercised during implementation. MemPalace and myKG are configured and their targets
smoke-tested for argument validity only.

**Reasoning**: MemPalace's full index is a ~15-minute hallway walk; myKG is 15–60 minutes and roughly
$4.36 per run in iqoqo. Firing either from an agent turn spends real money and real wall-clock for an
index nobody reads in that turn. The prohibition is not a style preference; it is the reason the
tiers exist.

### Knowledge-tool skills wrap scripts, not prose

**Chosen**: each of the four knowledge-tool skills is a `SKILL.md` plus a `scripts/` directory of
small Python wrappers that build the command line, apply the scope discovery, reject sensitive
targets, and report status. The skill prose explains when to reach for the tool; the script decides
how to call it.

**Alternative considered**: documenting raw CLI invocations in the rules file.

**Rejected** because the invocations carry a scope-discovery step, a sensitivity filter and a status
mode, and getting any of those subtly wrong in prose is how a command ends up indexing `.env`. iqoqo
already solved this with `run_mine.py`'s `is_sensitive_target()`; the same shape is used here.

**Scope names**: `.paiku-mempalace-scope.yaml`, `.paiku-mykg-scope.yaml`, wing `paiku`. Not
`.iqoqo-*`, obviously.

### myKG's active profile targets the host agent, not a hosted API

**Chosen**: `mykg_config.yaml` with `profile: agent-claude-code` shape, i.e. the host agent performs
extraction. Two reasons: extraction quality is better with a real model than with the default local
one, and a hosted-API profile would make every run bill an API account.

**Recorded caveat**: this profile is also the slowest. Combined with the tiering decision above, the
practical arrangement is: myKG is configured, its targets exist, and it runs in release CI — which is
exactly where iqoqo runs it.

### Port the redaction filter verbatim, including the fail-closed probe

**Chosen**: port `scripts/sync_agy_memory.sh` including all 14 redaction rules and, critically, the
probe that pipes two known-secret strings through the filter and refuses to sync if they survive.

**Reasoning**: agent transcripts routinely echo `.env` values, `Authorization` headers and CLI
invocations containing tokens. iqoqo's comment on this is exact: *"without this filter the synced
Markdown becomes a plaintext credential store that is then indexed into the knowledge graph and
committed to the memory repository."* That is the difference between an archive and an incident.

The probe matters as much as the rules. A `jq` build without the needed features silently produces
unredacted output, and an archive step that reports success while writing secrets is worse than one
that fails.

**Automated-daemon filter**: transcripts containing the extraction prompts themselves
(`You are extracting knowledge graph entities and edges for myKG`, `Task: Normalize entity names for
myKG`, and similar) are skipped. Indexing the indexer's own prompts wastes tokens and produces
self-referential noise.

### Symlink fan-out is declared in markdownlint config, not per tool

**Chosen**: `.markdownlint-cli2.jsonc` excludes `.agents/`, `.agent/`, `.opencode/`,
`.gemini/`, `.claude/`, `.antigravityignore`, `.github/copilot.md` and `.context/`, with a header
comment naming the reason — the files are symlinks, and markdownlint matches on the path it walks.

### The version in `.context/ai-memory/<version>/` comes from `version.py`, read programmatically

**Chosen**: the archive directory is `<version>` from the canonical version file, read by a script
rather than grepped in a shell, and `.graphifyignore` and `.paiku-mykg-scope.yaml` are re-pinned to it
as part of the release step.

**Depends on**: `versioning-and-release` establishes that canonical file and the release
checkpoint. Until then, `sync_agy_memory.sh` takes the version as an argument, exactly as iqoqo's
does, so this change is not blocked on that one.

## Risks / Trade-offs

- **A `.venv` with graphify and mykg is a heavy local dependency** (~hundreds of MB) → the venv is
  gitignored and created on demand by a Makefile target; no knowledge-tool target is required by any
  other target, so `make lint` and `make test` work without it.
- **Symlinks do not work on Windows without developer mode or admin rights** → documented in
  `docs/CONTRIBUTING.md` as a first-class fact rather than discovered by the first Windows
  contributor. The alternative — physical copies per tool — is what produces drift.
- **An agent reads `.agents/rules/paiku-standards.md` and over-applies a defect description as a rule**
  → the rules file separates *invariant* ("every tenant-scoped query needs a tenant predicate") from
  *known defect awaiting a change* ("the predicate in `energa_bills_estimate.sql` is inverted"), and
  marks the latter with the change that owns it. An agent must not "fix" a documented defect as a
  drive-by.
- **`mempalace mine` on a single file takes 1–2 s; a full index takes ~15 min, and an agent that
  cannot tell the difference will run the wrong one** → the skill scripts expose `status` as the first
  thing they print, and the rules file states the cost of each command inline.
- **`.context/ai-memory` grows without bound** → a per-version directory means old versions can be
  excluded by `.graphifyignore` and myKG scope, and pruning is a documented manual step rather than
  something the tooling does silently.
- **A `.antigravityrules` directive that instructs reading `.context/notes/plan/`** references a
  directory that does not exist in paiku (iqoqo's directive points at a path iqoqo also lacks,
  referencing a `.github/copilot-instructions.md` that is not there). The paiku directive is written
  only against paths that exist, and a check verifies each path it names.

## Migration Plan

1. Create `.agents/` with the rules file and the OpenSpec skills moved from `.agent/skills/` — using
   `git mv` so history follows the file. Verify nothing is lost.
2. Replace `.agent/skills` and `.opencode/skills` with symlinks; verify `git status` shows the
   expected renames and that both paths still open the same content.
3. Add the fan-out one tool at a time, running the symlink resolution test after each, so a failure
   names the tool being added rather than the whole batch.
4. Write the personas and workflows. These are additive.
5. Write the knowledge-tool configuration and skills. Smoke-test targets for argument validity.
6. Add the `Makefile`, run the fast knowledge sync once, confirm CodeGraph and Graphify produce a
   graph.
7. Port and run `sync_agy_memory.sh` on a single known transcript, confirm the output is redacted,
   and confirm a probe failure aborts rather than writing.
8. Rollback of steps 1–3 is `git revert`; the duplicates are recoverable from history.

## Open Questions

None. Every decision above is settled; none changes the specs, the approach, or the task breakdown.
