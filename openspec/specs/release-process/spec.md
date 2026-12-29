# release-process Specification

## Purpose

Defines how a release is cut, what refuses an invalid one, what a release produces, and what the roadmap
states about what is coming.

## Requirements

### Requirement: A release is cut by merging a release branch

A release SHALL be cut by merging a branch named for the version it releases. A merge into the default
branch from a branch that is not a release branch SHALL NOT produce a release. A version bump arriving
without a merge behind it SHALL be refused.

#### Scenario: A release branch is merged

- **WHEN** a branch named for a version merges into the default branch
- **THEN** a release is produced

#### Scenario: An ordinary feature branch is merged

- **WHEN** an ordinary branch merges into the default branch
- **THEN** no release is produced, and the run finishes without creating a tag

#### Scenario: A version bump is pushed directly

- **WHEN** a commit that changed the version reaches the default branch without arriving through a pull
      request
- **THEN** the release is refused, with a message stating that releases are cut by merging a release
      branch

#### Scenario: Several release branches are involved

- **WHEN** a commit reached the default branch through more than one pull request and any of their head
      branches is not a release branch
- **THEN** the release is refused and every head branch involved is named

### Requirement: The version must match the branch and the changelog

Before a release is produced, the expected version SHALL be derived from the branch name and every version
declaration SHALL be verified against it, and the changelog SHALL be verified to contain an entry for that
exact version. When several declarations disagree, all disagreements SHALL be reported together.

#### Scenario: A file declares the wrong version

- **WHEN** a release branch for one version has a file declaring another
- **THEN** the release is refused and the message names the file, the version found and the version
      expected

#### Scenario: The changelog has no entry

- **WHEN** a release branch merges and the changelog has no section for that version
- **THEN** the release is refused and the message says which section is missing

#### Scenario: Several declarations disagree

- **WHEN** more than one file declares a version that does not match the branch
- **THEN** every disagreeing file is reported in one message, rather than one per attempt

#### Scenario: The branch name carries no version

- **WHEN** a validation run cannot extract a version from the branch name
- **THEN** it refuses and states the expected branch name form

### Requirement: A release produces a tag, a release entry and the changelog section

A release SHALL create a version tag and a release entry whose body is that version's changelog section.
The tag SHALL point at the commit that triggered the release rather than at whatever the default branch
holds when the job starts. A release that has already been produced SHALL be skipped rather than failed, so
that re-running is safe.

#### Scenario: The release runs

- **WHEN** a qualifying merge is released
- **THEN** a tag named for the version exists at the triggering commit
- **AND** a release entry exists whose body is that version's changelog section

#### Scenario: Two merges are released quickly

- **WHEN** two qualifying merges reach the default branch in quick succession
- **THEN** each release's tag points at its own triggering commit, not at the later one

#### Scenario: The release workflow is re-run

- **WHEN** a release workflow runs again for a version already released
- **THEN** it reports that nothing was done and exits successfully, so a legitimate re-run after fixing a
      typo is distinguishable from a broken pipeline

#### Scenario: The release has no changelog section

- **WHEN** a release is attempted for a version with no changelog section
- **THEN** no tag and no release entry are created, and the run fails naming the version

### Requirement: The release artefact is verified before it is published

A release SHALL produce an artefact and verify that it contains everything the application needs to run.
A missing file SHALL fail the release. The check SHALL state which files were required and which were
absent.

#### Scenario: A required file is missing from the artefact

- **WHEN** the artefact is built without one of the application's required files
- **THEN** the release is refused and the missing file is named

#### Scenario: The artefact is complete

- **WHEN** the artefact is built
- **THEN** it contains the application's templates, its static assets, its server configuration and its
      database objects, and each is verified present

#### Scenario: A build step uses platform-specific syntax

- **GIVEN** a build step whose command form is valid only on one operating system
- **WHEN** the build is run on the other
- **THEN** it is caught by the release process rather than at the point of use, by running the build in
      the pipeline

### Requirement: The roadmap states what each planned version delivers

The repository SHALL contain a roadmap mapping planned versions to what they deliver, with each item a
checkbox, and with the dependencies between versions stated. A version's entry SHALL name the changes it
delivers. The roadmap and the changelog SHALL be separate documents, one recording what is planned and one
recording what happened.

#### Scenario: A reader asks what is coming

- **WHEN** a reader opens the roadmap
- **THEN** they see the planned versions in order, each with its deliverables and its dependencies

#### Scenario: A version is released

- **WHEN** a version is released
- **THEN** its roadmap item is marked done and the changelog gains the entry, in two separate documents

#### Scenario: The order changes

- **WHEN** the delivery order changes
- **THEN** the roadmap is edited to match, and its stated dependencies are updated with it

### Requirement: Contributors are told how to release

The contribution documentation SHALL state the branch model, that only a release branch merges to the
default branch, the commands for creating one and cutting a release, and what the gate refuses.

#### Scenario: A contributor finishes a change

- **WHEN** a contributor reads the contribution documentation before opening a pull request
- **THEN** it tells them to create a release branch for the next version, and that the pull request must
      target the default branch from it

#### Scenario: A contributor's pull request is refused

- **WHEN** a pull request is opened from an ordinary branch
- **THEN** the documentation explains that the request must come from a release branch, and why that is
      enforced at release time rather than as a pull-request check
