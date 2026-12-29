# secret-management Specification

## Purpose

Defines how credentials that must not be published are kept out of the paiku repository — including
its history — supplied only through configuration, rotated when they have been exposed, and
prevented from returning by a scanning gate.

## Requirements

### Requirement: Repository history contains no live credentials

No credential SHALL be present in any commit reachable from any published branch or tag. A rewrite
mechanism SHALL remove an exposed credential from history while preserving the commit graph, and the
rewrite SHALL be verified before it is published.

#### Scenario: A credential was committed and later removed

- **GIVEN** a credential value appeared in a commit that is an ancestor of the default branch
- **WHEN** the purge runs and afterwards the published history is scanned
- **THEN** no reachable object contains the credential value

#### Scenario: The rewrite would lose commits

- **GIVEN** the rewrite is about to be published
- **WHEN** the set of commits reachable from the default branch is compared before and after
- **THEN** the counts match, and the comparison is a gate on publishing rather than a report

#### Scenario: An exposed credential is rotated

- **GIVEN** a credential has been present in published history
- **WHEN** this change is completed
- **THEN** the credential has been invalidated at its provider and a replacement issued
- **AND** the rotation happened before the rewritten history was published

### Requirement: Credentials are supplied only through configuration

The application SHALL read every credential from deployment configuration or environment variables
and SHALL contain no credential default, fallback or working-tree value. A placeholder in an example
file SHALL be recognisable as a placeholder.

#### Scenario: The application starts with no configuration

- **WHEN** the application is imported without the required credential variables set
- **THEN** it fails with a message naming the missing variable, rather than falling back to a
  hardcoded value

#### Scenario: An example configuration file is committed

- **WHEN** a contributor adds a variable to the example configuration file
- **THEN** the value is a recognisable placeholder, and the file's header states that no value in it
  is a real credential

### Requirement: Secrets are prevented from returning by an automated gate

The repository SHALL contain a secret-scanning gate that examines the full git history, not only the
working tree, and SHALL be run both by continuous integration and by a local command intended as a
pre-commit check. The gate SHALL fail, rather than skip, when the scanner is unavailable. The
scanner's configuration, including any allowlist entries, SHALL be committed and each allowlist entry
SHALL state the reason it exists.

#### Scenario: A new secret is committed

- **GIVEN** a file containing a credential-shaped string is added in a commit
- **WHEN** the scanning gate runs
- **THEN** it exits non-zero and reports the file and line

#### Scenario: The scanner is not installed

- **WHEN** the local pre-commit command runs on a machine where the scanner is absent
- **THEN** it exits non-zero with a message saying the scanner could not be run, and does not report
  success

#### Scenario: A vendored third-party bundle contains a high-entropy string

- **GIVEN** a vendored JavaScript bundle contains a string that resembles a credential
- **WHEN** the scanning gate runs
- **THEN** the finding is suppressed by a committed allowlist entry that states the bundle is
  vendored third-party code, and a genuine credential added to a first-party file in the same tree is
  still reported

#### Scenario: A secret is committed and then deleted before review

- **GIVEN** a credential was added in one commit and removed in a later commit on a feature branch
- **WHEN** the scanning gate runs with full history depth
- **THEN** the credential is reported, because the gate examines history rather than the working tree

### Requirement: Local-only directories are excluded from version control

Directories holding local-only material — AI session archives, personal notes, local configuration
and build output — SHALL be excluded from version control by a correctly named ignore file, so that
they cannot be published by a bulk add.

#### Scenario: A local-only directory is bulk-added

- **GIVEN** a directory of AI session archives and personal notes exists in the working tree
- **WHEN** a bulk add of untracked files is staged
- **THEN** nothing from that directory is staged

#### Scenario: The ignore file is misspelled

- **GIVEN** an ignore file inside an ignored directory is named with a typo and therefore does not
  take effect
- **WHEN** the exclusion behaviour is tested
- **THEN** the test fails, because the misspelled file does not exclude anything

### Requirement: Exposure of the historical rewrite is documented

The security documentation SHALL record that the repository history was rewritten, on what date,
which credential classes were purged, and SHALL instruct anyone who cloned the repository before that
date to discard their clone and re-clone.

#### Scenario: A reader holds an old clone

- **WHEN** a reader with a pre-rewrite clone reads the security documentation
- **THEN** it tells them their clone still contains the purged credentials and that re-cloning is
  required
