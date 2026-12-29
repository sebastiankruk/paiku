# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

## 1. Canonical version

- [x] 1.1 Add `[project]` to `pyproject.toml` with `name = "paiku"`, `version = "0.10.0"` as the canonical
      declaration, the description, `readme = "README.md"`, `requires-python` and the licence expression,
      and verify `pip install -e .` succeeds
- [x] 1.2 Write `scripts/version.py` supporting read, explicit set, and major/minor/patch increments, and
      verify each increment produces the expected three-component result with the patch resetting on a
      minor bump
- [x] 1.3 Make the tool refuse a version lower than the canonical one, reporting both values, and verify
- [x] 1.4 Make the tool generate `version.py` from the canonical version with a header marking it
      generated, and verify the running application imports the generated value
- [x] 1.5 Make the tool sync `package.json`'s version, and verify both agree
- [x] 1.6 Verify the tool stages and commits nothing, and that a read-only run reports consistency without
      writing
- [x] 1.7 Replace `BUILD`'s timestamp with a revision derived from the commit, and change `app/fn.py:26` to
      report the version and the revision separately, and verify two commits that changed no version
      report the same version
- [x] 1.8 Write a consistency check failing when a generated file disagrees with the canonical version or
      when an unmarked file declares a version, and verify both failure modes
- [x] 1.9 Delete `update_version.sh`, whose BSD `sed -i ''` fails on GNU/Linux and whose `gdate` fallback
      calls `gdate` in both branches, and verify no reference to it remains
- [x] 1.10 Delete `tools/build.sh`, whose tar omits `paiku.ini` and whose build directory is not guaranteed
      to exist, and verify no reference to it remains

## 2. Changelog

- [x] 2.1 Write `CHANGELOG.md` at the repository root with a keep-a-changelog and semantic-versioning
      preamble, newest first
- [x] 2.2 Add the `0.10.0` section recording this change, and state plainly that releases before it are
      not recorded rather than reconstructing them
- [x] 2.3 Add `### Added`, `### Changed` and `### Fixed` subsections, and verify the changelog slicer can
      isolate one version's body
- [x] 2.4 Make the version tool scaffold an empty section for a new version at the top of the version list,
      and verify the heading it writes is exactly the one the gate requires
- [x] 2.5 Write the changelog convention into the contribution documentation: a bolded lead sentence
      describing the defect or feature, then what it was, why it mattered and what the fix is
- [x] 2.6 Verify a version's section body is retrievable verbatim for use as release notes

## 3. Roadmap

- [x] 3.1 Write `docs/ROADMAP.md` with `0.10.0` through `0.17.0`, each version listing the changes it
      delivers, and mark `0.10.0` done
- [x] 3.2 Record the dependencies explicitly: `purge-secrets-and-add-scanning` before
      `ai-development-setup`; `agpl-compliance-and-docs` before every change that adds a CI job;
      `test-suite` before `security-hardening` and `dashboard-performance`; `security-hardening` before
      `cost-and-savings-engine`; `dashboard-performance` before `cost-and-savings-engine`;
      `deployment-configuration` before `dockerize-and-migrate-deployment`
- [x] 3.3 Give each roadmap item a checkbox, and verify the mapping is checkable
- [x] 3.4 Keep the roadmap and the changelog as separate documents and verify each says only what it is for

## 4. Release gate

- [x] 4.1 Write `scripts/validate_release.py` deriving the expected version from the branch name, accepting
      the release and hotfix branch forms, and refusing with the expected form stated when it cannot
- [x] 4.2 Have it compare the canonical version, `version.py`, and `package.json`, collecting every
      disagreement into one message rather than failing on the first
- [x] 4.3 Have it require a changelog section for the exact version, and verify it refuses when absent
- [x] 4.4 Add the release-validation job to the quality workflow, running on release and hotfix branches
      for pushes and pull requests, and verify it is green on a conforming branch
- [x] 4.5 Rehearse every failure mode on a scratch branch: wrong version in one file, wrong version in two
      files, missing changelog section, and an unparseable branch name, and verify each is refused with
      the expected message
- [x] 4.6 Verify the gate is not wired as a check required on ordinary pull requests, and record in the
      workflow comment why the rule is enforced at release time instead

## 5. Release workflow

- [x] 5.1 Write the release workflow keyed on a push to the default branch, detecting whether the merge
      changed the version, and exiting green without action when it did not
- [x] 5.2 Make it look up the commit's pull request and refuse to release unless every head branch is a
      release branch, naming each, and verify a direct push is refused with that message
- [x] 5.3 Make it skip when the tag already exists, reporting it, and exiting successfully, and verify a
      re-run is not a failure
- [x] 5.4 Create the tag against the triggering commit rather than the branch head, and verify two quick
      releases tag their own commits
- [x] 5.5 Use the changelog section as the release body, and verify the published entry matches the section
      verbatim
- [x] 5.6 Concurrency limited to one release at a time and not cancelling a queued release, and verify
- [x] 5.7 Verify the whole release path once on `release/0.10.0`, producing the tag and the entry

## 6. Verified release artefact

- [x] 6.1 Build a release artefact with portable syntax that works on the deployment platform, and verify
      by running it there
- [x] 6.2 Verify the artefact contains the application's templates, static assets, server configuration and
      database objects, failing and naming any absent file
- [x] 6.3 Verify an artefact missing a required file is refused, and that the message names it
- [x] 6.4 Publish the artefact alongside the release once the image publication from
      `dockerize-and-migrate-deployment` lands, and verify the two agree

## 7. Documentation

- [x] 7.1 Write `docs/RELEASE_PROCESS.md` covering the branch model, the commands, what the gate refuses, the
      changelog convention, the pre-1.0 increment convention, and the recovery procedure for a bad release
- [x] 7.2 Add a release section to `docs/CONTRIBUTING.md` telling a contributor to create a release branch
      for the next version and open the pull request from it, and explaining why an ordinary branch's merge
      produces no release
- [x] 7.3 Document in the release process that the canonical version file is the packaging metadata and that
      the generated files must not be edited
- [x] 7.4 Add a check that the documentation names the actual canonical version file and the actual tool
      commands, failing on a discrepancy

## 8. Verification

- [x] 8.1 Verify `pip install -e .` succeeds and the installed distribution reports the canonical version
      and licence
- [x] 8.2 Verify the running application reports the version and the revision separately, and that two
      commits with no version change report the same version
- [x] 8.3 Verify the version consistency check fails on a hand-edited generated file and on a second
      unmarked version declaration
- [x] 8.4 Verify the gate refuses every rehearsed failure mode with its expected message, and passes on a
      conforming branch
- [x] 8.5 Verify the release workflow refuses a direct version push, skips an existing tag, and tags its
      own commit
- [x] 8.6 Verify the release artefact check refuses an incomplete artefact
- [x] 8.7 Verify every roadmap version maps to at least one named change and every change in this plan
      appears in exactly one version
