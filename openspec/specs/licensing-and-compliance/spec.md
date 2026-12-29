# licensing-and-compliance Specification

## Purpose

Defines how the licence paiku is released under is declared, kept consistent across every artefact
that states it, and satisfied by the running application under AGPL-3.0 section 13.

## Requirements

### Requirement: Licence is declared identically in every artefact that states it

The project SHALL be released under the GNU Affero General Public License, version 3 or (at your
option) any later version, identified by the SPDX expression `AGPL-3.0-or-later`. Every artefact
that states the licence — the `LICENSE` file, the `pyproject.toml` project table, the
`package.json` `license` field, `LICENSING.md`, and the README licence badge and prose — SHALL
state that same licence, and a check run by continuous integration SHALL fail when any of them
disagrees with the others.

The `LICENSE` file SHALL contain the complete, unabridged AGPL-3.0 text, including section 13
`Remote Network Interaction`. A `LICENSE` file missing that section is a defect, because the
network clause is the entire reason this project is licensed under the AGPL rather than the GPL.

#### Scenario: Metadata declares the licence rather than defaulting to a placeholder

- **WHEN** `pyproject.toml` is read
- **THEN** it declares `license` as the SPDX expression `AGPL-3.0-or-later` and names `LICENSE`
  as a licence file
- **AND** `package.json` declares the identical expression, not `ISC` and not an empty string

#### Scenario: A metadata field drifts from the others

- **GIVEN** `package.json` says `"license": "MIT"` while `pyproject.toml` says `AGPL-3.0-or-later`
- **WHEN** the licence check runs
- **THEN** it exits non-zero and names `package.json` and both values in the failure message

#### Scenario: The licence file is replaced with GPL or a truncated copy

- **GIVEN** `LICENSE` contains the GNU General Public License text, or the AGPL text with section
  13 removed
- **WHEN** the licence check runs
- **THEN** it exits non-zero and reports that the expected section is missing

#### Scenario: The repository is installed from packaging metadata

- **WHEN** a consumer runs `pip install -e .` in a clean checkout
- **THEN** it succeeds and the installed distribution reports licence `AGPL-3.0-or-later`

### Requirement: Source files carry the licence notice

Every Python module, shell script, Dockerfile, compose file, CI workflow and YAML configuration
file added or modified in this repository SHALL begin with a copyright line naming the copyright
holder and a notice stating that the file is free software under the AGPL, version 3 or later, with
a pointer to <https://www.gnu.org/licenses/>. A check run by continuous integration SHALL fail
when a listed file lacks the notice.

#### Scenario: A new file without a notice is committed

- **GIVEN** a new file under `app/` or `scripts/` has no copyright header
- **WHEN** the licence check runs
- **THEN** it exits non-zero and names the file

#### Scenario: Pre-existing files are brought under the notice

- **WHEN** the licence check runs on a repository where the existing Python modules carry no header
- **THEN** the headers are present on every listed file and the check passes

#### Scenario: Generated and vendored files are not required to carry a notice

- **GIVEN** a vendored third-party JavaScript bundle, a generated SVG, or a generated lockfile
- **WHEN** the licence check runs
- **THEN** it does not require a paiku copyright header on that file

### Requirement: Running application satisfies the AGPL network-interaction obligation

The running application SHALL present, to any user who interacts with it over a network, all four
Appropriate Legal Notices required by AGPL-3.0 section 5(d): a copyright notice, a statement that
there is no warranty, a statement that the work may be conveyed by the recipient under this
licence, and a statement of where to read the licence. The application SHALL also offer those users
the corresponding source of the version they are interacting with.

None of these notices may hardcode a hostname. The source location offered SHALL be resolved from
deployment configuration so that a deployment at a hostname other than the upstream project's still
points somewhere meaningful.

#### Scenario: A user views any authenticated page

- **WHEN** an authenticated user loads `/dashboard`
- **THEN** the rendered footer states the copyright, states that the software is provided without
  warranty, states that it may be conveyed under the AGPL-3.0 or later, links to the licence text,
  and links to the corresponding source for the running version

#### Scenario: The footer is inspected for hardcoded hostnames

- **GIVEN** the application is deployed at a hostname other than the upstream project's
- **WHEN** the footer is rendered
- **THEN** no hostname from the upstream deployment appears in the output, and the source link
  resolves to the configured source location

#### Scenario: The source location is not configured

- **GIVEN** no source location is set in the deployment's configuration
- **THEN** the footer renders the configured upstream repository as the default and logs a warning
  that the deployment-specific source location is unset

### Requirement: Licensing rationale is documented

The repository SHALL contain a `LICENSING.md` stating why the AGPL was chosen over the GPL, why the
chosen SPDX expression includes the "or later" clause, what section 13 obliges an operator of a
modified network deployment to do, and what licence a contributor's patch must carry to be
accepted. `LICENSING.md` SHALL make no claim about the accuracy of any financial figure the
application computes.

#### Scenario: A contributor asks what licence to submit a patch under

- **WHEN** a contributor reads `LICENSING.md`
- **THEN** it states the licence a patch must carry to be included, and explains the consequence of
  submitting a patch under a different or incompatible licence

#### Scenario: The documentation is checked for out-of-scope claims

- **WHEN** `LICENSING.md` is reviewed
- **THEN** it contains no statement about tariff accuracy, cost calculations, or savings figures

### Requirement: Terms page does not assert an unverified legal entity

The terms and conditions page SHALL NOT name a specific company as the operator. The operator's
identity SHALL be supplied through deployment configuration, and the page SHALL render an explicit
placeholder when it is unset.

#### Scenario: Operator identity is configured

- **GIVEN** the deployment configuration supplies an operator name
- **WHEN** a user loads `/terms-conditions`
- **THEN** the page names that operator

#### Scenario: Operator identity is not configured

- **GIVEN** the deployment configuration supplies no operator name
- **WHEN** a user loads `/terms-conditions`
- **THEN** the page renders an explicit placeholder stating that the operator identity has not been
  configured, rather than naming any entity
