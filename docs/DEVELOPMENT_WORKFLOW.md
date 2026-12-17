# Development Workflow

Internal engineering workflow for ongoing development. This document is not application content and is not served by the deployed application.

Use this for every OjasIMS implementation task after the foundation baseline.

## Rules to read first

Engineering guidelines live under `docs/engineering/` as follows:

| File | When it applies |
| --- | --- |
| `00-project-context.md` | Every task |
| `01-django-architecture.md` | Python under `apps/`, `common/`, and `config/` |
| `02-ui-ux-responsive.md` | Templates, CSS, and project JavaScript |
| `03-branding-design-system.md` | Templates, CSS, and project JavaScript |
| `04-business-logic.md` | Models, forms, views, services, selectors, `common/` |
| `05-security.md` | Every task |
| `06-testing.md` | Test modules and test settings |
| `07-development-workflow.md` | Every task |
| `08-authorized-delivery.md` | Every task (controlled owner-authorized mode when authorized) |

Also read the docs that match the task: status, decisions, design system, and the prototype page if one exists.

## Steps

1. Confirm the task id and the authorized feature scope.
2. Read the existing models, views, templates, and tests that the feature will touch. Do not assume the roadmap item is unfinished or finished without looking.
3. Read `docs/reference/frontend_v2/` for interaction ideas. Ignore demo data and browser storage.
4. Check `DECISION_LOG.md`.
   - Without owner authorization: if a pending decision blocks work, stop and ask.
   - With owner authorization: accept eligible recommended options that do not conflict with approved financial/security rules; record each acceptance in the decision log; continue.
5. Plan files, migrations, permissions, and tests. Under owner-authorized mode, do not wait for routine plan approval.
6. Implement only the authorized scope. Keep migrations additive. Reuse `common.permissions` and the base template.
7. Add tests. Run pytest with `config.settings.test`.
8. When the UI changes, check the viewports in `DESIGN_SYSTEM.md` and keyboard access.
9. Report files changed, test commands and results, manual checks, and remaining issues.
10. Update `DEVELOPMENT_STATUS.md` if the module status changed.
11. Without owner authorization: stop; do not start the next roadmap item. With owner authorization: continue through authorized subphases, local-commit after acceptance, then STOP at the overall scope boundary.
12. Do not push or deploy unless the user explicitly asks. Local commits after acceptance require either an explicit commit request or active local checkpoint authorization.

## Risk-based verification

When the owner authorizes risk-based verification, follow D-P022-09: targeted tests for affected functionality, reuse of valid prior evidence, reduced repetitive browser and large-volume ORM checks, and one full regression at final acceptance where practical. Record deferred noncritical coverage separately. Do not mark deferred or skipped checks as PASS. Always select `config.settings.test` explicitly for regression.

## Current roadmap boundary (post P022-BA / C118)

P022-BA consolidated UAT technical acceptance is **COMPLETE**. Human business acceptance remains **PENDING REVIEW**. Next authorized overall scope when granted: **P023 production preparation**, subject to documented prerequisites. Do not start P023, deploy, Neon access, business sign-off fabrication, operational MOT cutover, or operational fee-schedule activation without a new overall scope authorization. Production blockers remain open in `docs/P021_PRODUCTION_BLOCKER_REGISTER.md`.

## Prototype versus code

If a prototype field has no Django model, do not add the column because the HTML shows it. Record the gap in `DECISION_LOG.md` and ask (or accept a documented recommendation under owner-authorized mode when eligible).

If Django already has a working rule, such as Finance being enquiry view-only, do not loosen it to match a prototype that has no roles.

## What a task report should contain

- Completion status
- Files created or updated
- Migrations added, if any
- Pytest command and result, or a clear statement that tests were not run
- Viewports checked, or a statement that UI was not changed
- Decisions accepted or still pending
- Confirmation that production was not contacted; commit/push/deploy status
