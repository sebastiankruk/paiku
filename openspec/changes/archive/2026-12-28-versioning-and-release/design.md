## Context

See proposal.md — Why. The specifics that make the process worth designing rather than copying.

### The version is declared in three places and all three disagree

| Source | Value | Read by |
| --- | --- | --- |
| `version.py:5` | `VERSION=0.9` | `app/fn.py:26`, rendered into every page footer |
| `version.py:6` | `BUILD=1757013234113` | same |
| `package.json:4` | `"version": "1.0.0"` | npm, GitHub linguist, dependabot's npm ecosystem |
| `pyproject.toml` | — no `[project]` table at all | nothing |

`0.9` is not a semantic version. There is no patch component, so two different builds can both legitimately
be "0.9" and there is no way to order them.

### The hand-maintained scripts cannot run on the deployment platform

```sh
# update_version.sh:6-11
if [ `which gdate | wc -l` -eq 0 ];
then
  TS=`gdate +%s%3N`;
else
  TS=`gdate +%s%3N`;      # both branches identical
fi
```

Both branches call `gdate`. On a machine without GNU coreutils the script fails rather than falling back
to `date`. Line 3 is `sed -i ''`, BSD syntax, which on GNU/Linux produces
`sed: can't read : No such file or directory`. Line 14 is `git add version.py` — the versioning script
stages a file, which is a side effect a version tool should not have.

```sh
# tools/build.sh:7-17
tar -cjf .build/paiku.tar.bz2 app configuration migrations setup *.py *.sh *.txt README.md
```

`app` is included as a directory, so `static/` and `templates/` *are* in fact included — but
`paiku.ini` is not, `.build` is not guaranteed to exist, and the `sed -i ''` on line 3 fails on Linux.
Worth checking rather than assuming: the more defensible statement is that the release artefact's contents
are unverified, and the fix is to verify them.

### The footer conflates the version with the build timestamp

```python
# app/fn.py:26
vb=f'{VERSION}.{BUILD}'
```

`BUILD` is a millisecond timestamp, stamped by a commit hook that runs `gdate`. So the string shown to a
user is `0.9.1757013234113`, which is neither a version nor a build identifier in any recognisable form.
It also means every commit produces a new displayed "version", so "which version is deployed" has no
stable answer.

### What iqoqo's gate actually does, and what is worth copying

`scripts/validate_release.py`, 125 lines. The branch name is the source of truth:

```python
match = re.search(r"(?:release|hotfix)/(\d+\.\d+\.\d+)", ref)
if not match:
    die("Cannot extract version from branch name (expected release/X.Y.Z or hotfix/X.Y.Z)")
return match.group(1)
```

then it compares `pyproject.toml`, every `package.json` and requires `f"## [{version}]"` in the
changelog, failing with:

```python
errors.append(f"pyproject.toml has version '{pyproject_version}', expected '{version}'")
```

Two details are worth copying verbatim. First, the docstring's reasoning: *"The branch is the source of
truth for what is about to ship, so a mismatch with the packaging metadata is a release blocker rather
than a warning."* Second, the failure is a list, not the first failure — you see everything wrong at once
rather than fixing one thing and discovering the next.

### What cuyo-web adds, and why both are needed

iqoqo's `validate-release` runs on `release/*` pushes and pull requests. It does not check that the merge
*into* `main` came from a release branch — its `release.yml` triggers on `pull_request: closed` and
tests `startsWith(github.head_ref, 'release/')`, which does cover it.

cuyo-web takes the opposite approach and explains it at length: it looks up the commit's pull request on
a push event and refuses to tag unless every head ref matches `release/`:

```bash
HEADS="$(gh api "repos/${GITHUB_REPOSITORY}/commits/${SHA}/pulls" --jq '.[].head.ref' || true)"
if echo "$HEADS" | grep -qv '^release/'; then
  echo "::error::This commit came from a branch that is not release/*."
  exit 1
fi
```

with the reasoning stated: *"GitHub has no setting for it. Branch protection can require a pull request,
reviews and status checks, but it cannot say 'only branches matching this pattern may be merged' — that
would let anyone who can open a pull request choose the source branch, which is the thing the rule exists
to prevent."*

And the argument for checking it at release time rather than as a required pull-request check:

> *"A required check that is red on every non-release branch trains you to ignore red checks, and this
> project's whole gate philosophy is that a red gate means something. The release is the place where the
> mistake is expensive enough to be worth stopping for, so that is where it stops it."*

That is the right trade for a single-developer project with many `main`-bound feature branches.

### The roadmap's shape

Ten changes with real dependencies between them:

```text
purge-secrets ──► agpl-compliance ──► ai-development-setup
                        └──────────────► test-suite ──► security-hardening
                                                    └─► dashboard-performance ──► cost-and-savings-engine
deployment-configuration ──► dockerize-and-migrate-deployment
```

- `purge-secrets-and-add-scanning` fixes `.context/.gitignore`, which `ai-development-setup` needs, and
  adds the gitleaks allowlist that will otherwise flag vendored agent content.
- `agpl-compliance-and-docs` creates the CI workflow every later change adds a job to, and the
  `pyproject.toml` project table whose version is canonical.
- `test-suite` is the enabler for `security-hardening` and `dashboard-performance`: the tenant isolation
  tests and the budget tests need the harness.
- `security-hardening` must precede `cost-and-savings-engine`, because money figures readable and
  writable across tenants is precisely the risk that capability carries.
- `dashboard-performance` must precede `cost-and-savings-engine`, which aggregates over the daily series
  it produces and consumes the validity-predicate fix.
- `deployment-configuration` must precede `dockerize-and-migrate-deployment`, which replaces its
  artefacts.
- `versioning-and-release` precedes everything, since everything else is released under its process.

## Goals / Non-Goals

**Goals:**

- One version, three components, declared once, generated everywhere else.
- A release that cannot be produced from a merge of an ordinary feature branch.
- A changelog entry for every version, enforced rather than encouraged.
- A roadmap that turns ten changes into an ordered sequence with versions attached.
- A release artefact whose contents are verified.

**Non-Goals:**

- Automatic version calculation from conventional-commit messages. It produces
  `feat(perf)!: ...` → `2.3.1` and then a human edits it anyway. The branch name is the version.
- A published Python distribution on PyPI. `[project]` exists so tooling and licence checks have
  something to read; whether paiku is ever `pip install`-ed from an index is not this change's decision.
- Signed tags, provenance attestation, or a changelog generator. Valuable, and each is a separate piece of
  work with its own failure modes.
- Automatic branch protection configuration. GitHub has no setting for "only `release/*` may merge to
  `main`"; the workflow refuses instead.
- Retroactively writing changelog entries for the 144 existing pull requests. The first entry records the
  present state honestly, including that earlier history is not recorded.

## Decisions

### The packaging metadata is canonical; the runtime constant is generated

**Chosen**: `pyproject.toml`'s `version` is the single declaration. A tool reads it and generates
`version.py` and syncs `package.json`.

**Alternative considered — `version.py` canonical**, since it is what the application reads today.

**Rejected** because `version.py` cannot be read by shell tooling, npm, or the packaging ecosystem
without executing Python, and because a generated file that is also an input is a circular dependency on
whoever edits it. Generating *outward* from the standard metadata location means the one file a human
edits is the one every tool can read.

**`BUILD` becomes a revision, not a timestamp.** It is replaced by the commit the build came from, and
`app/fn.py:26` renders the version and the revision separately. A timestamp regenerated on every commit
makes the displayed version different on every commit, which is the opposite of a version.

### The gate is a release-time job, not a required pull-request check

**Chosen**: version validation runs on `release/*` and `hotfix/*` branches, and the release workflow
refuses to tag unless the merge's head branch matches `release/*`.

**Reasoning**: a required check that is red on every ordinary feature branch teaches you to ignore red
checks. On a single-developer project where most merges come from ordinary branches, that cost is paid
constantly and the gate protects nothing. The mistake — cutting a release from the wrong branch — is
caught at the moment it would matter, which is late on purpose.

**Both checks, not one**: iqoqo's validates the version against the branch; cuyo-web validates the branch
against the merge. Both are cheap, and each catches a case the other misses — a `release/0.12.0` branch
with the wrong version is caught by the first; a direct push to `main` with a correct version is caught
by the second.

### `main` is the only protected branch, and `release/*` must merge through a pull request

**Chosen**: the release workflow looks up the commit's pull request. A version bump arriving by direct
push to `main` is refused, because there is no merge behind it to attribute.

**Reasoning**: this is the one gate that genuinely cannot be configured as a branch-protection rule, so it
has to be in the workflow. It is also the check whose failure message has to be clearest, because it is
the one a developer will hit.

### The changelog is written for a reader, and the gate requires its heading

**Chosen**: keep-a-changelog structure, newest first, `## [X.Y.Z] - YYYY-MM-DD`, with `### Added`,
`### Changed`, `### Fixed` beneath. Entries are a bolded lead sentence describing the defect or feature,
then the narrative: what it was, why it mattered, what the fix is. The gate requires the exact heading
`## [X.Y.Z]` to exist before the merge.

**Why the heading check rather than a check that the file changed**: a version with an empty section is
worse than a version with no section, because it looks documented. Requiring the heading means the human
has to write something, and `sync_version` pre-creates an empty template so there is a place to write it.

**Why prose rather than commit subjects**: "Bump pillow from 12.1.1 to 12.2.0" tells a user nothing about
whether the upgrade was safe or whether it changed behaviour. iqoqo's entries are three to five sentences
each and routinely record a defect that was *not* fixed, which is more useful than a list that only records
what was.

### The release artefact is verified, not assumed

**Chosen**: the build produces a release artefact and then verifies it contains the application's
templates, static files and server configuration, failing if any is missing.

**Reasoning**: `tools/build.sh` exists and its contents have never been checked. The verification is
cheaper than the incident of discovering an artefact that cannot boot, and it is a test, so it stays
checked.

**Verified rather than assumed about the tar contents**: `tar ... app ...` does include `static/` and
`templates/`, so the concrete verified gaps are `paiku.ini`, the absent build directory, and the
GNU-incompatible `sed` on line 3. The requirement is written as "verify", not as "add what is missing",
so it holds regardless of which of those turns out to be true.

### Roadmap lives in the repository, mapped to versions, with checkboxes

**Chosen**: `docs/ROADMAP.md`, one section per planned version, each item a checkbox naming the change
that delivers it and what it delivers. Updated as releases are cut.

**Alternative considered**: deriving the roadmap from the pending planning changes.

**Rejected** because a roadmap derived from planning state cannot say *which version* something lands in,
which is the only question a reader of a roadmap has. The mapping is a human judgement about ordering and
sequencing, and it is written down.

**Kept separate from the changelog on purpose**: the changelog records what happened; the roadmap records
what will. Conflating them means one of the two is always wrong.

## Risks / Trade-offs

- **A new process on a project with 144 historical merges and no changelog** → the first entry records
  the present state and states plainly that earlier history is not recorded, rather than reconstructing it
  badly.
- **`main` becomes unmergeable except from `release/*`** → every ordinary feature merge now needs a
  release branch. That is the user's explicit request. The cost is real and it is stated in
  `docs/CONTRIBUTING.md` so it is a known workflow, not a surprise.
- **The gate refuses releases, and a false refusal blocks shipping** → the failure message names the
  expected version, the found version, and the exact edit. A gate that tells you the fix is a gate you
  fix rather than work around.
- **Generating `version.py` means it appears in diffs on every release** → that is the point; a generated
  file that changes only at release time is a file that cannot drift. It is marked as generated in a
  header so a reader knows not to edit it.
- **Semantic versioning forces a decision about pre-1.0 compatibility promises** → at `0.x`, breaking
  changes are expected. `security-hardening` breaks CSRF-free clients and cross-tenant writes and is
  therefore a minor bump, not a patch. The convention is stated so the choice is deliberate per release.
- **The roadmap commits to an order that reality may reorder** → the roadmap states its dependencies
  explicitly, so reordering it is a deliberate edit rather than a silent divergence from the plan.
- **A version bump is required on `main` for every merge**, since the gate runs on `main` too → the gate
  runs only on `release/*` and `hotfix/*`, and the release workflow's "is this merge a release?" test keys
  on the version having *changed*, so an ordinary merge finishes green and untouched.

## Migration Plan

1. Add `[project]` to `pyproject.toml` with `version = "0.10.0"` as the canonical declaration.
2. Write the version tool: read, bump, generate `version.py`, sync `package.json`, validate all
   declarations agree, and scaffold a changelog section.
3. Run it once; verify `version.py` and `package.json` are generated and consistent, and that the footer
   reports version and revision separately.
4. Delete `update_version.sh` and `tools/build.sh`; add the verified release-artefact build.
5. Write `CHANGELOG.md` with the `0.10.0` section recording this change and the state of the project,
   stating that earlier history is not recorded.
6. Write `docs/ROADMAP.md` with `0.10.0` through `0.17.0` and the dependencies between them.
7. Write `docs/RELEASE_PROCESS.md` and `docs/CONTRIBUTING.md`'s release section.
8. Add the release-validation job and the release workflow.
9. Rehearse the gate: create `release/0.10.0` from `main`, verify the job passes; introduce each failure
   mode — wrong version in one file, missing changelog section, bump by direct push — and verify each is
   refused with the right message.
10. Merge `release/0.10.0` and cut the first release under the new process.

**Rollback**: before step 10 nothing is released and steps 1–9 are revertible individually. After step 10,
the tag exists; the recovery is a `hotfix/0.10.1` branch, which the gate already accepts.

## Open Questions

None. The five decisions that could reasonably have gone another way — packaging metadata as canonical,
a release-time gate rather than a required check, a pull-request-attribution check as well as a version
check, prose changelog entries with a heading requirement, and a hand-written roadmap rather than a
derived one — are settled above, and none changes the specs or the task breakdown.
