# project-documentation Specification

## Purpose

Defines the public documentation set the project maintains so that a stranger can understand,
build, run, contribute to and report against it.

## Requirements

### Requirement: README presents the project with status badges and a feature summary

The README SHALL open with a status badge cluster wrapped in a container so it renders centred, and
SHALL include at least: the latest released version, the continuous-integration status of the
default branch, and the licence. It SHALL additionally include one static badge per pinned major
technology version. Exactly two badges — the version badge and the CI badge — read the repository;
every other badge SHALL be a static image that renders regardless of the viewer's access to the
repository, so that a private or untagged repository does not render a broken or misleading image.

The README SHALL also contain a feature summary, a technology list, a quick start that a reader can
run, a documentation index, a roadmap expressed as a task list of shipped and pending items, a
licence section, and an acknowledgements section.

#### Scenario: Badge cluster is present and correct

- **WHEN** the README is read
- **THEN** it contains a version badge, a CI badge and a licence badge inside a centring container
- **AND** at least one badge exists for each pinned major technology version

#### Scenario: Badge policy is enforced

- **GIVEN** a contributor adds a badge whose image URL reads the repository and is neither the
  version badge nor the CI badge
- **WHEN** the badge check runs
- **THEN** it fails and names the added badge, so adding a repository-reading badge is a deliberate
  decision rather than a judgement call

#### Scenario: Repository has no published release

- **GIVEN** the repository has never been tagged
- **WHEN** the README is rendered by a visitor with no access to the repository
- **THEN** every static badge still renders, and only the version badge reports that no release
  exists

### Requirement: Documentation set exists

The repository SHALL contain `docs/ARCHITECTURE.md`, `docs/INSTALL.md`, `docs/CONTRIBUTING.md`,
`docs/SECURITY.md` and `docs/DEPLOYMENT.md`, each indexed from the README. `docs/ARCHITECTURE.md`
SHALL describe the application layers, the PostgreSQL schema ownership by schema name, and the
separation between the Flask application, the SQL query resources, and the database functions and
views. `docs/INSTALL.md` SHALL describe both the Docker path and the legacy bare-metal path. The
three deployment documents — `INSTALL.md`, `DEPLOYMENT.md` and the deployment scripts — SHALL agree
with each other.

#### Scenario: A newcomer follows the install guide

- **WHEN** a reader follows `docs/INSTALL.md` from a clean checkout
- **THEN** every path, command and configuration key it names exists in the repository

#### Scenario: Documentation names a path that does not exist

- **GIVEN** `docs/ARCHITECTURE.md` names a directory that is not in the repository
- **WHEN** the documentation check runs
- **THEN** it fails and names the missing path

#### Scenario: Architecture guide describes the real schema layout

- **WHEN** `docs/ARCHITECTURE.md` is compared against the SQLAlchemy models
- **THEN** every schema named in the document — `pv`, `tenant`, `costs`, `service`, `task` — exists
  in the models, and any schema the models declare is named in the document

### Requirement: Contributing guide describes the specification-driven workflow

`docs/CONTRIBUTING.md` SHALL state that planning lives in `openspec/` and is canonical; that a
non-trivial change is proposed before it is written; that a change moves through propose, apply,
verify, sync-specs, archive; and that a release is cut from a release branch. It SHALL document the
commit message convention and the local commands that must pass before a pull request is opened.

#### Scenario: A contributor starts a non-trivial change

- **WHEN** a contributor reads `docs/CONTRIBUTING.md` before writing code
- **THEN** it directs them to create an OpenSpec change first and lists the artifacts that change
  must produce

#### Scenario: Local gate and CI gate are described identically

- **WHEN** the commands listed in `docs/CONTRIBUTING.md` are compared against the jobs defined in the
  continuous-integration workflow
- **THEN** each documented command corresponds to a CI job, and the document says so explicitly

### Requirement: Security disclosure route exists

The repository SHALL contain a `SECURITY.md` naming a contact route for reporting a vulnerability,
stating the supported version for which fixes are provided, and stating that a reporter should not
open a public issue for a suspected vulnerability. The route SHALL NOT require an account on the
issue tracker.

#### Scenario: A reporter reads the security policy

- **WHEN** a reporter reads `SECURITY.md`
- **THEN** it gives a concrete route to report a vulnerability and states which version receives
  fixes, without directing the reporter to a public issue

### Requirement: Community health files exist

The repository SHALL contain an issue template set offering a bug report and a feature request, and
a pull request template. The bug report template SHALL ask for the paiku version, the deployment
method, the PostgreSQL version, and — for a data defect — the tenant and date range, because those
are the facts needed to reproduce a dashboard or sync defect without a follow-up round trip. The
pull request template SHALL ask what the change does, why, and how it was checked.

#### Scenario: A bug is reported against a dashboard defect

- **WHEN** a user files a bug report about a dashboard or storage page
- **THEN** the template has already collected the version, deployment method, PostgreSQL version,
  tenant and date range needed to reproduce it

#### Scenario: A pull request is opened

- **WHEN** a contributor opens a pull request
- **THEN** the description body is pre-filled with sections for what changed, why, and how it was
  checked

### Requirement: Documentation is linted and cannot regress

Markdown in the README, `LICENSING.md`, `SECURITY.md`, `NOTES.md` and `docs/**` SHALL be linted by
continuous integration using a shared configuration file, so that a lint run locally and a lint run
in CI examine exactly the same set of files. Agent-tooling directories, the local-only context
directory and vendored third-party documentation SHALL be excluded, because they are symlink
duplicates or machine-generated.

#### Scenario: Local and CI lint examine the same files

- **GIVEN** a markdown file under `docs/`
- **WHEN** the lint is run locally and again by continuous integration
- **THEN** both runs report on that file, and both derive their file list from the same
  configuration file

#### Scenario: A symlinked agent-tooling file would be linted five times

- **GIVEN** a skill file reachable through `.agents/skills/`, `.opencode/skills/` and `.gemini/skills/`
- **WHEN** the lint runs
- **THEN** it reports on the file once, not once per symlink path
