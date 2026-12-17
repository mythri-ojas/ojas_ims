# Autonomous Development

The project owner may authorize owner-authorized continuous delivery for a named overall scope. When that authorization is active for the current task, follow this workflow instead of stopping for routine approvals.

## Workflow

1. Verify the previous accepted checkpoint (branch, HEAD, evidence, regression).
2. Review architecture and business requirements for the authorized scope.
3. Automatically accept eligible recommended decisions (record each in `docs/DECISION_LOG.md`).
4. Define exact schema and implementation scope from accepted architecture.
5. Implement the approved functionality.
6. Execute automated tests (focused, then full suite before checkpoints).
7. Execute security and migration checks under `config.settings.test`.
8. Execute browser verification when UI changed.
9. Correct in-scope defects; strengthen tests; re-verify.
10. Repeat until mandatory acceptance gates pass.
11. Update project documentation and verification packs.
12. Create an authorized **local** Git checkpoint.
13. Continue to the next authorized subphase.
14. **STOP** at the overall authorized scope boundary.

## Automatically authorized (when scope is granted)

- Recommended business/architecture decisions inside the authorized phase
- Required models, additive migrations, services, forms, views, templates
- Permission-helper extensions within approved matrices
- Responsive UI, isolated DB tests, browser verification, acceptance packs
- In-scope defect fixes, documentation updates, local Git commits after acceptance

## Never automatic — STOP and ask

- Git push, merge, or production deploy
- Neon / production DB access or `.env` changes
- Live MOT issuance or operational fee-schedule activation
- Destructive migrations or historical financial reassignment
- Changes to previously approved financial business rules
- Security permission expansion beyond the approved matrix
- External paid services or secret/credential changes
- Starting a phase outside the authorized overall scope (e.g. P018-B2 when only Centre Foundation is authorized)

## Safety rules that always remain in force

Preserve `05-security`, `04-business-logic`, `06-testing`, and production receipt/MOT gates. Owner-authorized mode does **not** authorize production operations.

Do not invent conflicting business rules. If an accepted recommendation conflicts with a previously approved financial/security rule, STOP.

## Risk-based verification (owner-approved)

When owner-authorized verification is authorized, apply the risk-based policy: prioritize accurate business functionality; avoid repeated full regression; reuse valid acceptance evidence; prefer targeted tests; reduce repetitive browser and large-volume ORM checks; consolidate documentation; time-box noncritical verification; defer excessive long-running noncritical tests with documented reasons.

Do not fabricate results, mark skipped or deferred tests as PASS, suppress failures, remove regression tests to save time, or weaken financial or security controls. Mandatory financial calculation, authorization, isolation, migration, and integrity checks must still pass. Run full regression once at final acceptance where practical, with `config.settings.test` selected explicitly. If full regression cannot finish within a reasonable budget, preserve actual results and do not claim success for unfinished coverage.

## Commits

Local commits after successful acceptance are authorized under owner-approved scope. Do not push/merge/deploy unless the user explicitly asks in that request.
