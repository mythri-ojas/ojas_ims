# Development Workflow

Read `docs/engineering/` and `docs/DEVELOPMENT_WORKFLOW.md` before editing. Implement only the authorized feature scope.

When **owner-authorized continuous delivery** is authorized for the current task, also follow `08-authorized-delivery.md`: accept eligible recommended decisions, implement sequential subphases, accept, and local-commit without stopping for routine approvals. Still STOP at the overall scope boundary and at hard safety boundaries.

## Before code

1. Inspect the existing app, templates, and tests that the feature touches.
2. Read the matching screens in `docs/reference/frontend_v2/` when the feature has a prototype.
3. List impacted files, dependencies, and open business questions.
4. If a rule, number format, fee, or new app is undecided **and owner authorization is not active**, write the question and wait. Do not guess.
5. If owner authorization is active, accept the architecture’s recommended option when it does not conflict with approved financial/security rules, and record it in `docs/DECISION_LOG.md`.

## While implementing

- Preserve working enquiry, auth, course, layout, and finance behavior outside the authorized change.
- Migrations are additive. Do not reset the database.
- Add tests in the same change. Run the relevant pytest modules. Under the owner-approved risk-based policy, prefer targeted tests and reuse valid prior evidence; do not mark deferred checks as PASS.
- Do not refactor unrelated apps.
- Do not push or deploy unless the user asks. Local commits after acceptance are allowed only when the user authorized local checkpoints or explicitly asked to commit.

## After implementing

Report changed files, commands run, pass/fail results, responsive checks, and anything still unresolved. Update `docs/DEVELOPMENT_STATUS.md` when a module’s status actually changes.

Under owner authorization, continue to the next authorized subphase after a successful local checkpoint. Otherwise stop.
