# versioning Specification

## Purpose

Defines the project's version as a single semantic version, declared once and generated everywhere else,
so that no two artefacts can disagree about what is deployed.

## Requirements

### Requirement: The version is a three-component semantic version

The project version SHALL consist of three numeric components separated by dots, with no implied patch
level. It SHALL increase monotonically. Two builds with the same version SHALL be the same release.

#### Scenario: The version is read

- **WHEN** the canonical version is read
- **THEN** it has three numeric components
- **AND** the footer reports it as that version rather than as a version combined with a timestamp

#### Scenario: Two commits differ but the version does not

- **WHEN** two commits on the same branch are compared
- **THEN** their declared version is identical unless a version change is present between them

#### Scenario: The revision is reported separately

- **WHEN** the running application reports its identity
- **THEN** it reports the version and the revision as two distinct values, so a commit that changed no
      version does not produce a different displayed version

### Requirement: The version is declared once and generated elsewhere

Exactly one file SHALL declare the project's version. Every other place the version is read — the runtime
constant the application imports, the package manifest, and any build metadata — SHALL be generated from
that declaration by a tool. A file whose version is generated SHALL be marked as generated, and a check
SHALL fail if a generated file has been edited to disagree with the declaration.

#### Scenario: The canonical version is changed

- **WHEN** the canonical version is bumped
- **THEN** every generated file is brought into agreement by running the tool
- **AND** the application reports the new version after the next start

#### Scenario: A generated file is hand-edited

- **GIVEN** a generated version file has been edited to a value other than the canonical one
- **WHEN** the consistency check runs
- **THEN** it fails and names the file, the found value and the expected value

#### Scenario: A second file declares a version

- **WHEN** a file is added containing a version declaration that is not the canonical one and not marked
      as generated
- **THEN** a check fails naming the file, so a second source of truth cannot be introduced unnoticed

#### Scenario: The tool is run without changes

- **WHEN** the version tool runs with no version change requested
- **THEN** it verifies consistency and reports that no change was needed, and it does not stage or commit
      anything

### Requirement: The version can be bumped deliberately

The version tool SHALL support setting an explicit version and supporting increments of the major, minor
and patch components. A bump SHALL refuse to move the version backwards, and SHALL report the version
before and after.

#### Scenario: A patch is released

- **WHEN** the tool is asked for a patch increment
- **THEN** the patch component increases and the other two are unchanged

#### Scenario: A minor is released with breaking changes

- **WHEN** the tool is asked for a minor increment
- **THEN** the minor component increases and the patch component resets
- **AND** the pre-1.0 compatibility convention is stated, so the choice of increment is deliberate

#### Scenario: A bump would move the version backwards

- **WHEN** a version lower than the canonical one is requested
- **THEN** the tool refuses and reports both values

### Requirement: The version is documented as reproducible

The release process documentation SHALL state which file declares the version, how to bump it, what each
increment means for this project before and after the first major version, and which files are generated
and must not be edited.

#### Scenario: A contributor needs to release

- **WHEN** a contributor reads the release documentation
- **THEN** it tells them the canonical file, the exact command to bump, and that the generated files must
      not be edited

#### Scenario: The documentation names the wrong file

- **WHEN** the release documentation names a file that is not the canonical declaration
- **THEN** a check fails naming the discrepancy
