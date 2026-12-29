# knowledge-tooling Specification

## Purpose

Defines how MemPalace, CodeGraph, Graphify and myKG are configured for this repository, what question
each one answers, and the cost boundary that keeps the expensive engines out of interactive sessions.

## Requirements

### Requirement: Each knowledge tool is configured with committed configuration and scope

Each supported knowledge tool SHALL have a committed configuration file naming the repository's scan
paths and exclusions, and a committed scope file. Exclusions SHALL cover version-control metadata,
virtual environments, dependency trees, build output, indexer output directories and any local-only
material. Configuration files SHALL be committed even though the runtime state they produce is not.

#### Scenario: A contributor clones the repository

- **WHEN** a contributor wants to run a knowledge tool
- **THEN** the configuration and scope files it needs are present in the clone, so nothing has to be
  reconstructed from another machine

#### Scenario: A scan would include local-only material

- **GIVEN** the local-only notes and session-archive directories exist
- **WHEN** the resolved scan scope is printed
- **THEN** neither directory appears in it

#### Scenario: A scan would include indexer output

- **GIVEN** a knowledge tool has produced its own output directory
- **WHEN** the scope is resolved for any tool
- **THEN** no tool's output directory is included in any other tool's input, so indexes do not index
  each other

#### Scenario: Runtime state is not committed

- **WHEN** a knowledge tool has been run
- **THEN** its index and cache directories are excluded from version control, and a check verifies
  that the exclusion matches the directories the tool actually creates

### Requirement: Each tool is documented with the question it answers

Each configured knowledge tool SHALL be documented with the single question it is for, so that an
agent reaching for it does not reach for the wrong one. The symbol-level dependency tool answers where
a symbol is defined and what depends on it; the architecture-graph tool answers how the layers
connect; the conversation-memory tool answers why a decision was taken in a past session; the
formal-ontology tool answers how domain concepts relate as modelled entities.

#### Scenario: An agent asks a symbol question

- **WHEN** an agent needs to know what calls a function or what a change would affect
- **THEN** the rules direct it to the symbol-level dependency tool, and state that a frontend route
  name and a backend route handler do not correspond by name alone

#### Scenario: An agent asks a decision question

- **WHEN** an agent needs to know why something was built the way it was
- **THEN** the rules direct it to the conversation-memory tool rather than to the code search

### Requirement: The cost boundary between fast and expensive synchronisation is enforced

Fast, local, token-free synchronisation SHALL be safe to run after any commit. Expensive
synchronisation SHALL be available only as an explicit target, SHALL be documented with its cost and
duration, and SHALL NOT be invoked by any automated hook, post-commit step or agent instruction.

#### Scenario: An agent finishes a commit

- **WHEN** an agent has committed changes
- **THEN** the fast synchronisation target is documented as safe to run, with no token cost

#### Scenario: An agent considers a full synchronisation

- **WHEN** an agent considers running the expensive synchronisation
- **THEN** the rules state it is reserved for scheduled release automation or explicit manual
  invocation, and state its expected duration and cost

#### Scenario: A hook would run the expensive synchronisation

- **GIVEN** no automated hook, post-commit step or agent instruction references the expensive
  synchronisation target
- **WHEN** a check greps the repository for references to it outside its own documentation
- **THEN** it finds none, so the cost boundary cannot be reintroduced by accident

#### Scenario: A single document needs mining

- **WHEN** an agent has changed one specific document
- **THEN** the rules direct it to the single-target mining command and state its expected duration,
  rather than to a full re-index

### Requirement: Knowledge-tool commands are wrappers, not prose instructions

Each knowledge-tool skill SHALL provide executable wrappers that construct the command line, apply
scope discovery, refuse sensitive targets, and report status. The skill documentation SHALL describe
when to reach for the tool; the wrapper SHALL decide how to invoke it. A wrapper SHALL refuse any
target matching a sensitive path pattern — environment files, private keys, certificates and
credential files — without consulting the documentation.

#### Scenario: A wrapper is pointed at an environment file

- **WHEN** a mining wrapper is invoked with an environment file as its target
- **THEN** it refuses before invoking the underlying tool, naming the reason

#### Scenario: Status is requested before any index exists

- **WHEN** a status wrapper is run in a clone where the tool has never been invoked
- **THEN** it reports that no index exists and names the command to create one, rather than failing or
  reporting an empty index as a healthy one

#### Scenario: The wrapper and the documented command diverge

- **GIVEN** the rules document a knowledge-tool invocation
- **WHEN** a check compares the documented invocation against what the wrapper actually executes
- **THEN** it fails, so an agent following the documentation and an agent following the wrapper cannot
  do different things
