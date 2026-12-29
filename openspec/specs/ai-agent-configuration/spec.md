# ai-agent-configuration Specification

## Purpose

Defines how the project's agent rules, skills and workflows are stored once and made reachable by
every supported agent tool, and what those artefacts are required to say about this repository.

## Requirements

### Requirement: Agent content is stored once and reached by every tool through symlinks

The repository SHALL hold exactly one copy of every agent rule, skill and workflow. Every other
tool-specific directory SHALL contain only relative symlinks into that canonical location. Adding an
agent artefact SHALL mean adding it in the canonical location, and a check SHALL fail if a second
physical copy of the same artefact exists.

#### Scenario: Two tool directories reference the same skill

- **WHEN** two different tool directories resolve to a skill
- **THEN** both resolve to the same file, confirmed by comparing inode identity rather than by
  comparing contents

#### Scenario: A physical duplicate appears

- **GIVEN** a copy of a skill exists outside the canonical directory as a regular file
- **WHEN** the duplication check runs
- **THEN** it fails and names both paths

#### Scenario: A symlink points at a missing target

- **GIVEN** a symlink whose target does not exist
- **WHEN** the link resolution check runs
- **THEN** it fails and names the link, by opening the target rather than by listing the link

#### Scenario: The repository is cloned at a different path

- **GIVEN** the repository is cloned somewhere other than where it was authored
- **WHEN** every agent symlink is opened
- **THEN** all of them resolve, because the links are relative and carry no absolute path from the
  authoring machine

### Requirement: The ruleset describes this repository accurately

The repository SHALL contain a ruleset that is always active for any agent working in it. The ruleset
SHALL state, as invariants, the things an agent cannot cheaply rediscover: that PostgreSQL holds the
application's expensive computation and that its functions under `setup/db/functions/` are
load-bearing; that every tenant-scoped query must be scoped by the authenticated tenant; that shared
rendering helpers must not perform database work; that planning lives in `openspec/` and is
canonical; and the commit message convention.

The ruleset SHALL additionally record, separately labelled from the invariants, the specific known
defects awaiting a change, each naming the change that owns it, so that an agent does not treat a
documented defect as a rule or repair it as a drive-by.

The ruleset SHALL NOT contain instructions about technologies, frameworks, domain models or
architectural layers that this repository does not use.

#### Scenario: An agent reads the rules and plans a change

- **WHEN** an agent reads the ruleset before modifying a query
- **THEN** the ruleset states the tenant-scoping invariant and identifies the query as
  tenant-scoped, so the agent scopes its change correctly

#### Scenario: An agent encounters a documented defect

- **WHEN** an agent encounters the inverted validity predicate in the bill-estimate query
- **THEN** the ruleset records it as a known defect owned by a named change, not as an invariant to
  enforce, and not as an unrelated bug to fix in passing

#### Scenario: The ruleset is checked for foreign content

- **WHEN** the ruleset is compared against the technologies this repository actually depends on
- **THEN** it names no framework, datastore, queue or domain model absent from the dependency
  manifest

#### Scenario: The ruleset names a path

- **WHEN** every repository-relative path named in the ruleset is checked
- **THEN** each path exists, so an agent is never directed to a file that is not there

### Requirement: Personas and workflows that transfer are rewritten for this repository

The repository SHALL contain the task-shaped skills and sub-agent workflows that apply to a Flask and
PostgreSQL application — code review, security audit, test authoring, planning, implementation,
technical communication, and an AI-tool context harmoniser — plus the six OpenSpec workflows. Each
SHALL be written against this repository's stack. Personas whose subject matter belongs to a different
domain or web stack SHALL NOT be copied.

#### Scenario: A transferred persona is inspected

- **WHEN** a persona skill is read
- **THEN** it refers to this repository's stack, its database functions and its planning layout, and
  contains no instruction premised on a framework or domain this repository does not use

#### Scenario: A persona asserts something false about this repository

- **GIVEN** a persona names a route, table, function or command that does not exist here
- **WHEN** a check resolves every such reference
- **THEN** it fails and names the unresolved reference

#### Scenario: The OpenSpec workflows are reachable

- **WHEN** each of the six OpenSpec workflows is invoked by name
- **THEN** it resolves, from every tool directory that is supposed to expose it

### Requirement: The OpenCode configuration exposes the rules, skills and knowledge servers

The repository SHALL contain an OpenCode configuration naming the canonical rules file as an
instruction source, the canonical skills directory as the skills path, and the knowledge-tool MCP
servers that are available. It SHALL deny reads and edits of environment files and deny shell commands
that dump environment variables or print environment file contents.

#### Scenario: A session starts

- **WHEN** an OpenCode session opens in this repository
- **THEN** the canonical rules file is loaded as an instruction
- **AND** the canonical skills are offered

#### Scenario: An agent tries to read an environment file

- **WHEN** an agent attempts to read or edit a file matching the environment-file pattern
- **THEN** the operation is denied by configuration rather than succeeding

#### Scenario: An agent tries to dump the environment

- **WHEN** an agent attempts to run a command that prints environment variables or the contents of an
  environment file
- **THEN** the command is denied by configuration

### Requirement: Agent-tool markdown is linted once, not once per symlink path

Markdown belonging to the agent tooling SHALL be excluded from the repository's markdown lint, because
the same file is reachable through several tool directories and linting each path reports every finding
once per path.

#### Scenario: A skill file is reachable through five directories

- **WHEN** the markdown lint runs over the repository
- **THEN** findings in that skill file are reported zero times rather than five times

#### Scenario: The exclusion is verified

- **GIVEN** the agent-tool directories are listed in the lint configuration's exclusions
- **WHEN** a check compares the configured exclusions against the actual tool directories
- **THEN** it fails if a tool directory exists that is not excluded, so adding a tool cannot
  reintroduce the duplicate findings
