# Workflow: Code Reviewer

Role: `paiku-code-reviewer`.

1. Inspect `git diff main...HEAD` against tenant isolation, CSRF, SQL performance, config hygiene, and licensing.
2. Verify Alembic revisions are linear (`len(revision) <= 32`) and DDL functions are applied deterministically.
3. Verify tests cover every modified behavior and edge case.
4. Report actionable findings ordered by severity.
