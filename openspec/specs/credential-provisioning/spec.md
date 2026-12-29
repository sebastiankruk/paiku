# credential-provisioning Specification

## Purpose

Defines how a credential reaches the application and how the database role that owns the
application's data is created from the same source, without a shell script sourcing a Python file
to do it.

## Requirements

### Requirement: One credential value reaches both the application and the database role

A database credential SHALL be declared once. The application and the process that creates or
alters the database role SHALL read that same value, so that a password changed in one place
cannot leave the application and the database disagreeing.

#### Scenario: The role is created

- **WHEN** the database role is created or its password altered
- **THEN** the password used is the one the application reads
- **AND** no second copy of the value is read from a different file

#### Scenario: The password is rotated

- **WHEN** the credential is changed in its one declared location
- **THEN** the application and the database role receive the new value
- **AND** re-running the role creation applies it again

#### Scenario: The role already exists

- **WHEN** the role already exists and the password is being re-applied
- **THEN** the password is altered to the current declared value
- **AND** the operation succeeds when run more than once

### Requirement: No shell script sources a Python file to read a parameter

A shell script SHALL NOT read a configuration value by sourcing a file that is not shell source.
Parameter values SHALL reach the templated database scripts by a mechanism whose input format is
declared and does not depend on a file being valid in two languages at once.

#### Scenario: A parameter is read

- **WHEN** a shell script needs a parameter value to template a database script
- **THEN** it reads it from the environment or from a declared-format file
- **AND** no Python file is sourced as shell

#### Scenario: The mechanism is inspected

- **WHEN** the mechanism used to pass parameters to a database script is read
- **THEN** the format of its input is stated where the mechanism is defined
- **AND** the mechanism does not depend on a file being valid Python and valid shell simultaneously

### Requirement: A credential is not written to a temporary file to be read once

A process that templates a database script with a credential SHALL NOT leave the credential
readable on disk. Where an intermediate file is required, its permissions SHALL prevent another
user from reading it, and it SHALL be removed when the process ends.

#### Scenario: An intermediate file is created

- **WHEN** a credential must be written to a file to be passed to a process
- **THEN** the file is created so that another user cannot read it
- **AND** the file is removed when the process that created it ends

#### Scenario: The process is interrupted

- **WHEN** the process is interrupted after creating the file
- **THEN** the file does not remain readable to another user
