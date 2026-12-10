# Testing Strategy

## Risk-based verification policy (owner-approved, D-P022-09)

Prioritize accurate business functionality. Avoid repeated full regression execution. Reuse existing valid acceptance evidence. Do not repeat unchanged successful scenarios unnecessarily. Prefer targeted tests for affected functionality. Reduce repetitive browser verification and unnecessary large-volume ORM testing. Consolidate verification documentation. Time-box noncritical verification. Defer excessive long-running noncritical tests with documented reasons.

Do not fabricate test results. Do not mark skipped or deferred tests as PASS. Do not suppress actual test failures. Do not remove existing regression tests merely to reduce execution time. Do not weaken approved financial or security controls.

Mandatory financial calculation, authorization, data isolation, migration, and financial integrity checks must still pass. Run the full regression suite once at final acceptance where practical, with `DJANGO_SETTINGS_MODULE` set explicitly to `config.settings.test`. If full regression exceeds a reasonable execution budget, preserve actual completed results, report the interruption, and defer remaining coverage. Do not claim full regression success when it has not completed.

## Automated tests

Runner: pytest with pytest-django. `pytest.ini` sets:

```text
DJANGO_SETTINGS_MODULE = config.settings.test
```

`config/settings/test.py` forces an in-memory SQLite database and a fast password hasher. It sets placeholder environment variables only when they are missing, then replaces `DATABASES` so tests do not use Neon.

Run from the project root:

```powershell
pytest
pytest apps/enquiries/tests
```

`python manage.py test` is not the default. `manage.py` loads `config.settings.local`, which reads `DATABASE_URL`. On PostgreSQL, Django’s test runner still connects to that host to create a test database. Do not use it against a shared or production Neon URL.

This foundation task did not run pytest. Existing enquiry tests are described in `DEVELOPMENT_STATUS.md`. A future task may claim a pass only after the command exits successfully in that task.

## What each feature must cover

- Valid input persists the expected rows.
- Invalid input returns errors and writes nothing.
- Anonymous requests redirect to login.
- Each relevant role is allowed or rejected. Include Finance where view and edit differ.
- Unique constraints and duplicate submits.
- Multi-model actions roll back together.
- Totals: agreed fee, amount collected, and outstanding due stay consistent.
- Identifier generation does not collide when two creates overlap, once that generator exists.

Use Django’s test client and the patterns in `apps/enquiries/tests/`. Prefer factories already in `apps/enquiries/tests/factories.py` for enquiry fixtures.

## Regression

After a feature change, run that app’s tests and the enquiry suite. Enquiry is the only workflow with coverage, so it is the regression baseline for permissions, follow-up, and the dashboard overdue list.

Do not drop or skip tests to make a run green. If a test is wrong, change it in the same task and say why.

## Manual browser testing

Required when templates, CSS, or navigation change. Automated tests do not replace it.

Exercise the changed flow as a staff user: open, submit valid data, submit invalid data, and use the back path. Check empty and error states.

Viewports: 320, 375, 390, 768, 1024, 1440, and 1920 px. Confirm there is no page-level horizontal scroll, no covered buttons, and that tables scroll inside their container. Keyboard: reach every control, see focus, and close modals with Escape.

Record manual results separately from pytest. “Looks correct in a screenshot” is not a completed check.

## Accessibility

Target WCAG 2.2 AA for new UI: labels, contrast, focus, and status text that does not rely on color alone. There is no automated accessibility suite in the repo yet. Until one is added, record manual keyboard and zoom checks in the task report.

## Release acceptance

A Release 1 feature is acceptable when:

1. The approved behavior is implemented on the server.
2. New and regression pytest modules pass under `config.settings.test`.
3. Role checks are enforced in views, not only in templates.
4. Migrations are backward-compatible and were not applied to production as part of development.
5. Responsive notes list the viewports that were actually checked.
6. Open questions from `DECISION_LOG.md` that the feature depends on are marked confirmed.

## P017-B2.3 financial allocation tests

Prefer `manage.py test --settings=config.settings.test` for finance modules (project practice). Cover:

- Baseline capture identity, duplicates, cross-admission, reversed exclusion, draft→activation boundary
- FIFO single/multi installment, same-date sequence, partial payments, unscheduled remainder
- No-schedule / draft / superseded no-ops; payment idempotency; overpayment reject
- Atomic rollback of payment/receipt/sequence when allocation or audit fails
- Receipt amount = payment amount (not per allocation); Fee Dues outstanding unchanged by allocation rows
- Activation guard remains fail-closed even after `PaymentAllocation` exists

Module: `apps/finance/tests/test_fee_allocation.py`. Evidence: `docs/verification/p017-b2-3/`.
**P017-B2.3A:** 35 allocation tests + full suite **456 passed** under `config.settings.test` (SQLite `:memory:`).

## P017-B2.4 reconciliation tests

Cover allocation/baseline reversal, fee-change review events, payment during review, empty replacement drafts, stale-draft guards, synthetic activation + rollback, permissions, and Fee Dues KPI separation. Module: `apps/finance/tests/test_fee_reconciliation.py`. Evidence: `docs/verification/p017-b2-4/`.
**P017-B2.4 / B2.4A:** 17 reconciliation tests + full suite **473 passed**; fresh/upgrade `0008` + Scenario AY seven-width browser evidence under `docs/verification/p017-b2-4/`.

**P017-B2.5 / B2.5A:** installment due/overdue/aging + Fee Dues classification + `0009` watermarks; full suite **519 passed**; fresh/upgrade `0009` + Scenario CM evidence under `docs/verification/p017-b2-5/`.

**P017-B2A:** consolidated lifecycle A–F + activation guard; full suite **528 passed**; fresh/sequential `0006–0009` evidence under `docs/verification/p017-b2a/`. PostgreSQL concurrency plan documented, not executed.

**P017-B3.1 / B3.1A:** fee follow-up model foundation tests (`test_fee_followup_models.py`, 18); A–BR matrix under `docs/verification/p017-b3-1/acceptance-matrix-a-br.md`; full suite **546 passed**; fresh/upgrade `0010` evidence under `docs/verification/p017-b3-1/`.

**P017-B3.2 / B3.2A:** operations acceptance (`test_fee_followup_operations.py`, 29; A–EZ matrix); fresh/upgrade `0011` + seven-width browser under `docs/verification/p017-b3-2/`; full suite **575 collected / 575 passed** (`config.settings.test`).

**P017-B3.3 / B3.3A:** interactions/promises (`test_fee_followup_interactions.py`, 19; A–HG + ADD-01…08); fresh/upgrade `0012` + 77 seven-width screenshots under `docs/verification/p017-b3-3/`; full suite **594 collected / 594 passed** (`config.settings.test`). PostgreSQL concurrency plan-only.

**P017-B3.4 / B3.4A:** closure/reopen (`test_fee_followup_lifecycle*.py`; A–JZ + TC01–TC07 + E2E A–N + mandatory §11 chain); fresh/upgrade `0013` + 98 seven-width screenshots under `docs/verification/p017-b3-4/`; full suite **655 collected / 655 passed** (`config.settings.test`). PostgreSQL concurrency plan-only.

**P017-B3.5 / B3A / B4 / B4A:** Fee Dues workspace + dashboard; ORM N+1 fix; full suite **690 passed**; evidence `docs/verification/p017-b4a/`.

## P018 Expense Management tests

**P018-A:** Architecture documentation only. ARC01-ARC45 in `docs/verification/p018-a/`.

**P018-B1 / B1A:** `apps/finance/tests/test_expense_categories.py` (22) + `test_expense_categories_b1a.py` (15); browser 56×0 + 0 console errors in `docs/verification/p018-b1/`; acceptance pack `docs/verification/p018-b1a/`; full suite **727 passed**.

**P018-CF:** `apps/core/test_centres.py` + `test_centre_memberships.py`; ARC/CF packs under `docs/verification/p018-cf-*/`; suite **748 passed**.

**P018-B2 / B2A ACCEPTED (C56):** `test_expenses_b2.py` + `test_expenses_b2a_acceptance.py`; pack `docs/verification/p018-b2a/` — matrix **150/150**, E2E A–L, suite **776**, browser **70/0**.

**P018-B3 / B3A ACCEPTED (C58):** `test_expenses_b3.py` + `test_expenses_b3a_acceptance.py`; pack `docs/verification/p018-b3a/` — matrix **160/160**, E2E A–N, full suite **794 passed**, browser **84/0**, console **0**. PostgreSQL concurrency plan documented, not executed.

**P018-B4 / B4A ACCEPTED (C60):** `test_expenses_b4.py` + `test_expenses_b4a_acceptance.py`; pack `docs/verification/p018-b4a/` — matrix **200/200**, full suite **814 passed**, browser **112/0**.

**P018-B5 / B5A ACCEPTED (C62):** `test_expenses_b5.py` + `test_expenses_b5a_acceptance.py`; pack `docs/verification/p018-b5a/` — matrix **287/287**, recurring E2E A–O (generate/approve/pay/reverse, skip/pause, centre isolation, leap-year schedule), full suite **835 passed**, browser **98/0**, console **0**.

**P018-B6 / B6A ACCEPTED (C64):** `test_expenses_b6.py` + `test_expenses_b6a_acceptance.py`; pack `docs/verification/p018-b6a/` — matrix **230/230**, reporting E2E A–T, full suite **845 passed**, browser **112/0**. No B6 migration.

**P018-B7 / B7A ACCEPTED (C66):** `test_expense_dashboard_b7.py` + `test_expenses_b7a_acceptance.py`; pack `docs/verification/p018-b7a/` — matrix **220/220**, dashboard E2E A–T, browser **112/0**. No B7 migration.

**P018-BA ACCEPTED (C67):** `test_expenses_ba_acceptance.py`; pack `docs/verification/p018-ba/` — matrix **≥300**, E2E A–Y, browser **196**. Development accepted; production not authorized.

**P019-A COMPLETE (C68):** Architecture documentation — pack `docs/verification/p019-a/`.

**P019-B1/B1A ACCEPTED (C69–C70):** `test_faculty_compensation_b1.py`, `test_faculty_compensation_b1a_acceptance.py`; packs `docs/verification/p019-b1/` + `p019-b1a/`. Matrix **≥160**; E2E A–O; browser **84**.

**P019-B5/B5A ACCEPTED (C77–C78):** `test_faculty_compensation_b5.py`, `test_faculty_compensation_b5a_acceptance.py`; packs `docs/verification/p019-b5/` + `p019-b5a/`. Matrix **225**; E2E A–T; browser **112**. Schema remains `finance.0022`.

**P019-B6/B6A ACCEPTED (C79–C80):** `test_faculty_compensation_dashboard_b6.py`, `test_faculty_compensation_b6a_acceptance.py`; packs `docs/verification/p019-b6/` + `p019-b6a/`. Matrix **150**; E2E A–O; browser **84/0/0**; ORM flat. Schema remains `finance.0022`.

**P019-BA ACCEPTED (C81):** `test_faculty_compensation_ba_acceptance.py`; pack `docs/verification/p019-ba/`. Matrix **310**; E2E A–Y; browser **196/0/0**; suite **929**. P019 development complete.

**P020-A ACCEPTED (C82–C83):** Architecture-only — pack `docs/verification/p020-a/`. Matrix **60/60**.

**P020-B1/B1A ACCEPTED (C84–C85):** foundation tests; matrix **120**; E2E A–O; packs `docs/verification/p020-b1/` + `p020-b1a/`.

**P020-B2/B2A ACCEPTED (C86–C87):** `test_unified_financial_activity_b2.py`, `test_unified_financial_activity_b2a_acceptance.py`; packs `docs/verification/p020-b2/` + `p020-b2a/`. Matrix **180**; E2E A–T; browser N/A. Schema remains `finance.0022`.

**P020-B3/B3A ACCEPTED (C88–C89):** `test_unified_financial_balances_b3.py`, `test_unified_financial_balances_b3a_acceptance.py`; packs `docs/verification/p020-b3/` + `p020-b3a/`. Matrix **200**; E2E A–Y; browser N/A. Schema remains `finance.0022`.

**P020-B4/B4A ACCEPTED (C90–C91):** `test_unified_financial_centres_b4.py`, `test_unified_financial_centres_b4a_acceptance.py`; packs `docs/verification/p020-b4/` + `p020-b4a/`. Matrix **180**; E2E A–Y; browser N/A. Schema remains `finance.0022`.

**P020-B5/B5A ACCEPTED (C92–C93):** `test_unified_financial_dashboard_b5.py`, `test_unified_financial_dashboard_b5a_acceptance.py`; packs `docs/verification/p020-b5/` + `p020-b5a/`. Matrix **200**; E2E A–Y; browser **112**. Schema remains `finance.0022`.

**P020-B6/B6A ACCEPTED (C94–C95):** `test_unified_financial_reports_b6.py`, `test_unified_financial_reports_b6a_acceptance.py`; packs `docs/verification/p020-b6/` + `p020-b6a/`. Matrix **220**; E2E A–Y; browser **126**. Schema remains `finance.0022`.

**P020-BA ACCEPTED (C96):** `test_p020_ba_acceptance.py`, `test_p020_ba_orm_budget.py`; pack `docs/verification/p020-ba/`. Matrix **400**; E2E A–AH; browser **196**. Schema remains `finance.0022`. **P020 COMPLETE** for R1 development.

**P021-A ACCEPTED (C97–C98):** Security audit/architecture only. Evidence: `docs/verification/p021-a/`.

**P021-B1/B1A ACCEPTED (C99–C100):** Auth security unit + acceptance harness, browser 70, suite 1049. Evidence: `docs/verification/p021-b1/`.

**P021-B2/B2A ACCEPTED (C101–C102):** Authorization acceptance harness + unit tests, browser 112, suite 1057. Evidence: `docs/verification/p021-b2/`.

**P021-B3/B3A ACCEPTED (C103–C104):** Centre isolation acceptance harness + unit tests, browser 140, suite 1066. Evidence: `docs/verification/p021-b3/`.

**P021-B4/B4A ACCEPTED for development gates (C105–C106):** financial integrity harness + unit tests, browser 126, suite 1075; F-PG-01 OPEN. Evidence: `docs/verification/p021-b4/`.

**P021-B5/B5A ACCEPTED for development gates (C107–C108):** private file + receipt delivery harness (272), unit tests, browser 112, suite 1087; F-FILE-02 done; F-FILE-01 app done / prod storage PENDING; F-PG-01 OPEN. Evidence: `docs/verification/p021-b5/`.

**P021-B6/B6A ACCEPTED for development gates (C109–C110):** application/production security harness (316), unit tests, browser 126, suite 1096; F-HDR-02/F-LOG-01 app done with deploy/shipping PENDING; F-PG-01 OPEN. Evidence: `docs/verification/p021-b6/`.

**P021-BA ACCEPTED (C111):** consolidated security acceptance harness (230), PDF visual raster, browser **238**, suite **1097**; F-PG-01 OPEN; F-FILE-01 prod PENDING. Evidence: `docs/verification/p021-ba/`. **P021 COMPLETE** (application-level). **P022 not started.**

## P022 isolated UAT

**P022-A ACCEPTED (C112):** planning + isolated environment only. Settings: `config.settings.uat` (disposable `.uat/` SQLite + media). Safety: `common.uat_safety`. Commands: `seed_uat_synthetic`, `reset_uat_synthetic`, `cleanup_uat_artifacts`. Automated: `apps/core/tests/test_uat_safety.py`. Environment smoke **30/30**; browser smoke **49/0/0**; full suite **1101 passed**. Business scenario UAT is **not** part of pytest and remains **NOT EXECUTED** until P022-B*. Evidence: `docs/verification/p022-a/`.

**P022-B1/B1A ACCEPTED (C113):** institute operations UAT technical suite `apps/core/tests/test_p022_b1_operations_uat.py` (+ browser/ORM packs). Full suite **1110 passed**; browser **140/0/0**. Human business UAT sign-off remains pending. Evidence: `docs/verification/p022-b1/`.

**P022-B2/B2A ACCEPTED (C114):** student finance UAT technical suite `apps/core/tests/test_p022_b2_student_finance_uat.py` (+ browser/ORM/recon packs). B2 **165** scenarios technical PASS; browser **147/0/0**; sampled recon variance **0.00**. Human business UAT sign-off remains pending. Evidence: `docs/verification/p022-b2/`.

**P022-B3/B3A ACCEPTED (C115):** expense and faculty compensation UAT technical suite `apps/core/tests/test_p022_b3_expense_faculty_uat.py` (+ browser/ORM/recon packs). B3 **120** scenarios technical PASS; browser **182/0/0**; recon variance **0.00**; full suite **1126 passed**. Human business UAT sign-off remains pending. Evidence: `docs/verification/p022-b3/`.

**P022-B4/B4A ACCEPTED (C116):** unified financial reporting UAT technical suite `apps/core/tests/test_p022_b4_unified_finance_uat.py`. UFIN **50** TECHNICAL PASS; representative browser **21/0/0**; recon variance **0.00**; full suite **1128 passed**. Human business UAT sign-off remains pending. Evidence: `docs/verification/p022-b4/`.

**P022-B5/B5A ACCEPTED (C117):** usability, security and operational UAT suite `apps/core/tests/test_p022_b5_usability_security_uat.py`. AUTH **25** and UX **20** TECHNICAL PASS; representative browser **27/0/0**; focused regression **31 passed**; accepted B4 full regression **1128** reused. Human business UAT sign-off remains pending. Evidence: `docs/verification/p022-b5/`.

**P022-BA ACCEPTED (C118):** consolidated technical acceptance suite `apps/core/tests/test_p022_ba_consolidated_uat.py`. Catalogue **565 TECHNICAL PASS**; focused regression collected **33**, exit code **0**; full suite collected **1133**, exit code **0**. Human business acceptance remains pending. Evidence: `docs/verification/p022-ba/`.
