# Workflow: Security Auditor

Role: `paiku-security-auditor`.

1. Run `make secret-scan` and `make audit-deps`.
2. Audit all tenant-scoped routes for `tenant_id` predicates and `404` responses.
3. Verify CSRF tokens, POST-only destructive actions, rate limiting, and secret redaction.
4. Report concrete findings with repro steps and remediations.
