# Cursor Workflow

Use this for every OjasIMS implementation task after the foundation baseline.

## Rules to read first

Cursor loads `.cursor/rules/` as follows:

| File | When it applies |
| --- | --- |
| `00-project-context.mdc` | Every task |
| `01-django-architecture.mdc` | Python under `apps/`, `common/`, and `config/` |
| `02-ui-ux-responsive.mdc` | Templates, CSS, and project JavaScript |
| `03-branding-design-system.mdc` | Templates, CSS, and project JavaScript |
| `04-business-logic.mdc` | Models, forms, views, services, selectors, `common/` |
| `05-security.mdc` | Every task |
| `06-testing.mdc` | Test modules and test settings |
| `07-development-workflow.mdc` | Every task |

Also read the docs that match the task: status, decisions, design system, and the prototype page if one exists.

## Steps

1. Confirm the task id and the single feature in scope.
2. Read the existing models, views, templates, and tests that the feature will touch. Do not assume the roadmap item is unfinished or finished without looking.
3. Read `docs/reference/frontend_v2/` for interaction ideas. Ignore demo data and browser storage.
4. Check `DECISION_LOG.md`. If the feature needs a pending decision, stop and ask.
5. Write a short plan: files, migrations, permissions, and tests. Wait when the user asked to approve the plan first.
6. Implement only that feature. Keep migrations additive. Reuse `common.permissions` and the base template.
7. Add tests. Run pytest with `config.settings.test`.
8. When the UI changes, check the viewports in `DESIGN_SYSTEM.md` and keyboard access.
9. Report files changed, test commands and results, manual checks, and remaining issues.
10. Update `DEVELOPMENT_STATUS.md` if the module status changed.
11. Stop. Do not start the next roadmap item in the same task.
12. Do not commit, push, or deploy unless the user explicitly asks.

## Prototype versus code

If a prototype field has no Django model, do not add the column because the HTML shows it. Record the gap in `DECISION_LOG.md` and ask.

If Django already has a working rule, such as Finance being enquiry view-only, do not loosen it to match a prototype that has no roles.

## What a task report should contain

- Completion status
- Files created or updated
- Migrations added, if any
- Pytest command and result, or a clear statement that tests were not run
- Viewports checked, or a statement that UI was not changed
- Decisions still pending
- Confirmation that production was not contacted and that no commit was made, unless those were requested
