# session-memory Specification

## Purpose

Defines how agent session transcripts are archived for later recall: version-scoped, redacted of
credential material before they touch disk, excluded from version control and from every indexer, and
navigable by a naming convention.

## Requirements

### Requirement: Session transcripts are archived under a version-scoped directory

Agent session transcripts SHALL be archived as Markdown under `.context/ai-memory/<version>/`, where
`<version>` is this project's version. The archive SHALL use a stable filename derived from the
session identifier, so the same conversation always lands at the same path.

#### Scenario: A session is archived

- **WHEN** a session transcript is converted
- **THEN** the result is a Markdown file under the directory named for the project's current version
- **AND** its filename derives from the session identifier

#### Scenario: The archive is examined across versions

- **GIVEN** transcripts were archived under two different project versions
- **WHEN** the archive directory is listed
- **THEN** they are separated by version, so a release can pin one version's transcripts and exclude
  the others

### Requirement: Credential material is redacted before the transcript is written

The conversion SHALL redact credential material before writing anything to the destination. At
minimum, the following SHALL be redacted: PEM private-key blocks; AWS access key identifiers;
Google API keys; OpenAI-style `sk-` keys; GitHub personal-access and OAuth tokens; Anthropic keys;
Stripe, Slack and JWT credentials; Fernet and other base64 key material of key length;
`Authorization`, `Proxy-Authorization` and bearer or basic credential payloads; URLs carrying
userinfo; and assignments to secret-shaped names.

#### Scenario: A transcript echoes an environment file value

- **GIVEN** a transcript containing a value read from an environment file
- **WHEN** it is converted
- **THEN** the value appears as a redaction marker and the plaintext value appears nowhere in the
  written file

#### Scenario: A transcript contains an authorization header

- **WHEN** a transcript containing an authorization header or bearer payload is converted
- **THEN** the credential portion appears as a redaction marker

#### Scenario: The written file is scanned after conversion

- **WHEN** the archive step finishes
- **THEN** every written file is scanned for the probe patterns, and a file that still contains one
  is reported as a failure of the archive step

### Requirement: The archive step refuses to run when redaction is unavailable

Before writing anything, the archive step SHALL verify that its redaction filter actually redacts, by
passing known-secret probe strings through it and checking the result. If the filter's runtime cannot
perform the substitution, the step SHALL exit non-zero having written nothing, and SHALL name the
missing capability.

#### Scenario: The filter runtime lacks a substitution

- **GIVEN** the redaction filter cannot apply one of its rules
- **WHEN** the archive step runs its self-check
- **THEN** the self-check finds an unredacted probe value
- **AND** the step exits non-zero
- **AND** no file was written to the archive

#### Scenario: The self-check is not skipped

- **GIVEN** a step could plausibly run the conversion without the self-check
- **WHEN** a check inspects the archive step's exit path
- **THEN** the self-check precedes the first write, so it cannot be bypassed by a code path that
  writes directly

### Requirement: Automated daemon transcripts are not archived

Transcripts that are the knowledge tools' own extraction, normalisation or merge conversations SHALL be
skipped, identified by their instruction prompts. The step SHALL report how many transcripts were
skipped for this reason.

#### Scenario: A myKG extraction transcript is encountered

- **GIVEN** a transcript containing a knowledge tool's entity-extraction instruction
- **WHEN** the archive step processes it
- **THEN** it is skipped and counted as an automated daemon transcript

#### Scenario: The skip count is reported

- **WHEN** the archive step completes
- **THEN** its summary reports how many transcripts were archived, redacted, skipped as daemon
  transcripts, and skipped as already up to date

### Requirement: The archive is excluded from version control and from indexing

The archive directory SHALL be excluded from version control, and SHALL be excluded from every
configured indexer's input. Where the archive is reached through a symlink, the exclusion SHALL apply
to the symlink path as well as the target, because indexers match on the path they walk.

#### Scenario: A bulk add is staged

- **WHEN** untracked files are bulk-added
- **THEN** nothing from the archive is staged

#### Scenario: An indexer resolves its scope

- **WHEN** each configured indexer resolves the paths it will read
- **THEN** the archive directory and any symlink pointing into it are absent from that list, including
  the version-specific path

#### Scenario: Only the current version is indexed

- **WHEN** an indexer resolves its scope and more than one version directory exists
- **THEN** only the directory named for the current version is included

### Requirement: Archiving is idempotent and reports what it did

The archive step SHALL leave an already-archived destination untouched when it is at least as new as
its source, so that repeated runs neither rewrite nor corrupt the archive. It SHALL print a summary
counting each outcome.

#### Scenario: The same transcript is archived twice

- **WHEN** a transcript is archived and the step is run again with no change to the transcript
- **THEN** the destination file's modification time is unchanged
- **AND** the summary reports it as already up to date

#### Scenario: The transcript changes

- **WHEN** a previously-archived transcript is newer than its archived destination
- **WHEN** the archive step runs again
- **THEN** the destination is rewritten from the redacted content and the summary reports it as
  archived

#### Scenario: A destination file cannot be written

- **WHEN** the archive step cannot write its destination
- **THEN** it exits non-zero and names the destination, and no temporary file containing unredacted
  content is left behind
