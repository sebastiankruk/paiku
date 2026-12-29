# container-image Specification

## Purpose

Defines the application image as a reproducible build artefact with a fixed interpreter, a fixed
dependency set, a non-root runtime user, and a build context that excludes build tooling and
local-only material.

## Requirements

### Requirement: The image builds from a clean checkout with one command

The repository SHALL provide a build definition that produces the application image from a clean
checkout with a single documented command, without requiring any state that is not in version control.
The interpreter version and the dependency set SHALL be pinned in the repository rather than chosen by
the machine.

#### Scenario: A clean build

- **WHEN** the build command is run in a fresh clone on a machine with no prior state
- **THEN** it succeeds and produces an image containing the application

#### Scenario: The declared interpreter differs from the machine's default

- **GIVEN** the machine's default interpreter is a different version
- **WHEN** the image is built
- **THEN** the image uses the declared version, verified by reporting the interpreter version from
  inside the built image

#### Scenario: The dependency set is resolved

- **WHEN** the image is built
- **THEN** every dependency is installed from the declared manifest, verified by running the
  application's dependency check inside the image

### Requirement: The runtime layer carries no build tooling and no local-only material

The image's runtime layer SHALL contain the application, its runtime dependencies and nothing else.
It SHALL NOT contain the compiler toolchain, the virtual environment used for building, caches,
version-control metadata, indexer output, local-only directories, agent-tooling directories, or any
file excluded from version control.

#### Scenario: The build toolchain is absent

- **WHEN** the built image is inspected for a compiler or a package manager that only a build stage
  needs
- **THEN** it is not present

#### Scenario: Local-only material is absent

- **GIVEN** the repository contains a local-only notes directory, a session-archive directory, an
  indexer output directory and a local virtual environment
- **WHEN** the built image is inspected for each of them
- **THEN** none is present

#### Scenario: The build context stays small

- **GIVEN** the repository contains an indexer output directory larger than the application source
- **WHEN** the build runs
- **THEN** the context sent to the builder excludes it, verified by a check asserting the ignore file
  covers every such directory

### Requirement: No credential is baked into the image

The image SHALL contain no configuration file holding a real credential. Configuration SHALL be
supplied at run time from the environment. The generated configuration files SHALL be gitignored, and
a check SHALL fail if a file that is gitignored is nonetheless added to the image.

#### Scenario: The image is inspected for configuration

- **WHEN** the built image is searched for the application's generated configuration file
- **THEN** it is absent, because it is produced at start-up from the environment

#### Scenario: A gitignored file is added to the build context

- **GIVEN** a file that version control excludes
- **WHEN** a check compares the image ignore file against the version-control ignore list
- **THEN** it fails and names the file

### Requirement: The runtime user is not root

The image SHALL run the application as a non-root user that owns the directories the application needs
to write, and the image SHALL declare that user so the runtime does not have to guess.

#### Scenario: The container's user is inspected

- **WHEN** the built image's declared runtime user is inspected
- **THEN** it is not the root user

#### Scenario: The application writes to its data directory

- **WHEN** the container runs and the application writes its session state and its logs
- **THEN** the writes succeed, because the runtime user owns the data directory

### Requirement: The image reports what it is

The built image SHALL declare its version and revision, taken from the repository's canonical version
and from the commit it was built from, so a running container can be identified without inspecting the
host.

#### Scenario: The running container is identified

- **WHEN** the version is queried from a running container
- **THEN** it reports the project's version and the commit the image was built from

#### Scenario: A development build has no commit

- **WHEN** the image is built from a working tree with no commit
- **THEN** the revision reports a development marker rather than an empty string
