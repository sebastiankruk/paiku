## Why

The project has a version and it is wrong in four different ways at once. `version.py` declares
`VERSION=0.9`, which is not semantic versioning: there is no patch level, so "which 0.9 is deployed" has
no answer. `package.json` declares `"version": "1.0.0"` — a different number again, in a file that is
an untouched `npm init` stub pointing at a repository name that no longer exists. `pyproject.toml` has no
`[project]` table at all, so packaging metadata declares nothing. There is no `CHANGELOG.md`, so the 144
merged pull requests have no record of what any of them did.

Versioning is also maintained by hand, with two shell scripts that cannot run on the platform this
project is deployed on. `update_version.sh` uses BSD `sed -i ''`, which fails on GNU/Linux with
`sed: can't read : No such file or directory`, and its `gdate` fallback is inverted — both branches of the
conditional call `gdate`, so on a machine without GNU coreutils the script fails rather than falling back
to `date`. `tools/build.sh` has the same BSD `sed`, and produces `.build/paiku.tar.bz2` from a tar
command that **excludes `static/` and `templates/`** and `paiku.ini` — a release artefact that could not
boot if it were unpacked.

Releases are whatever a merge to `main` happens to be. Nothing records that a version was cut, so there
is no tag, no release, and no way to answer "what is deployed?" except by looking at
`app/fn.py:26`, which renders `f'{VERSION}.{BUILD}'` into the footer — meaning the *build timestamp* is
doing the work the *version* should be doing. The user has asked for the alternative to be established:
a release cut when a `release/X` branch merges, with continuous integration checking that the version in
the code matches the branch name, as iqoqo does. And with ten changes in this plan, the changelog and a
version-tagged roadmap are how the sequence becomes followable.

## What Changes

- A semantic version with three components, declared once in the packaging metadata, from which the
  runtime constant and the other manifests are generated rather than maintained beside it. No file
  declares a version by hand.
- The hand-maintained versioning scripts are removed and replaced by one version tool that bumps,
  generates, and verifies, and a build script that produces a release artefact that is verified to
  contain what the application needs.
- A changelog in the repository root, following the keep-a-changelog structure with semantic versioning,
  recording what changed in each version and why — not a list of commit subjects.
- A release process: work lands on `release/X.Y.Z`; the merge into `main` is the release; a merge from a
  branch that is not a release branch cannot produce a release.
- A continuous-integration gate that derives the expected version from the branch name and fails unless
  every version declaration agrees with it and the changelog has an entry for it. The check is not a
  status that has to be added to a branch-protection list by hand; it is a job that fails the release.
- A release workflow that creates the tag and the release from the changelog entry, keyed to the commit
  that triggered the run rather than to whatever the default branch holds when the job starts.
- A roadmap document mapping planned versions to the changes they deliver, with each item a checkbox, so
  the ten changes in this plan become an ordered sequence rather than ten parallel intentions.
- The footer stops rendering a build timestamp as though it were part of the version, and reports the
  version and the revision separately.
- The first entry in the changelog records the state of the project as it stands, so the history is not
  simply absent.

## Capabilities

### New Capabilities

- `versioning`: the project has one canonical semantic version, generated into every place it is read,
  verified to be consistent, and never edited by hand in more than one place.
- `release-process`: a release is cut by merging a release branch, the merge is refused unless the
  version matches the branch and the changelog, the tag and release are created from that merge, and the
  roadmap states what each planned version delivers.

### Modified Capabilities

None. First change in the project, so `openspec/specs/` is empty.

## Impact

- **New**: `CHANGELOG.md`, `docs/ROADMAP.md`, `docs/RELEASE_PROCESS.md`, a version tool, a changelog
  slicer, a release workflow, and a release-validation script.
- **Changed**: `pyproject.toml` (gains `[project]` with the canonical version), `version.py` (generated),
  `package.json` (version synced, license corrected), `app/fn.py:26` (version and revision reported
  separately), `docs/CONTRIBUTING.md`.
- **Removed**: `update_version.sh` and `tools/build.sh`, both of which use BSD `sed` syntax that fails on
  the deployment platform and, in the build script's case, produce an artefact that excludes the
  application's templates and static files.
- **CI**: a release-validation job, added by `agpl-compliance-and-docs`'s workflow, and a release
  workflow. `dockerize-and-migrate-deployment` adds the image build to it.
- **Depends on**: `agpl-compliance-and-docs` for the `pyproject.toml` project table and the CI workflow
  this change adds a job to. It is the first change applied, because every later change is released under
  the process it establishes.
- **Sequencing**: this change is version `0.10.0` and everything else in the plan is `0.11.0` onward.
  The release that introduces the process is cut the old way, by hand, exactly once.
