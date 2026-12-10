# Development Status

Inspection date: 25 November 2026. Branch `feature_1` (same commit as `develop`: `91c551c`). `main` does not yet contain the enquiry commit.

OjasIMS-R1-P002 re-checked this baseline and executed the isolated test suite. Details are in `docs/BASELINE_TEST_REPORT.md`: 30 tests discovered, 30 passed, 0 failed, 0 skipped. `manage.py check` and `makemigrations --check --dry-run` under `config.settings.test` both exited 0. The module table below is unchanged because this task added no behavior.

Status labels:

- **Working** — usable behavior and persistence, with known limits.
- **Partial** — some real behavior, important gaps remain.
- **Stub** — app is installed but has no domain model or workflow.
- **Not started** — no module.

`README.md` is older than this status. It still describes enquiry models as future work.

## Modules

| Module | Status | Evidence |
| --- | --- | --- |
| Project skeleton, settings, WhiteNoise, Gunicorn, Render blueprint | Working | `config/`, `requirements/base.txt`, `render.yaml`, `build.sh` |
| Custom user and roles | Working | `accounts.User`, migration, Django admin. No in-app user screens. |
| Login and logout | Working | P006 premium responsive login on `auth_base.html` with official branding. Django auth URLs, CSRF, redirects, and POST logout unchanged. No password-reset UI. |
| Shared layout | Working | P004 shell plus P005 official logo branding in sidebar/offcanvas, compact topbar brand, favicon, and logo fallback. Auth layout is separate from the shell. |
| Dashboard | Partial | P007 KPIs + P013/P014 admissions/batches. P015-B2 collections. **P017-B4/B4A ACCEPTED** (C47–**C48**): Fee Dues overview. **P018-B7** Expense Overview. **P019-B6/B6A ACCEPTED (C79–C80):** Faculty Compensation Overview strip. Batch Action Centre grouping still unavailable. Still login-only for access. |
| Course master | Partial | P011 UI plus P013 `course_code` (2-letter, unique) for batch numbers. Still no fee/duration/category (B3 remainder). |
| Enquiry list, create, edit, search, pagination | Working | P009 listing workspace with summary cards, search, status/course/date filters, sorting, page-size allowlist, and pagination. P008 New Enquiry modal preserved. Single course per enquiry. |
| Enquiry follow-up | Working | P010 follow-up workspace (`/enquiries/follow-ups/`) with Today/Overdue/Upcoming cards, due-now filter, search/filters, enhanced record modal, history. Atomic status/schedule update preserved. |
| Enquiry permissions | Working | View: all current roles. Manage: all except Finance. Converted/Closed: Admin, Manager, Director. Superuser treated as Admin. |
| Enquiry identifier | Partial | `ENQ-YYYY-####` on save. Not concurrency-safe. |
| Batches | Partial | P013 Batch Management: create/edit, B5 numbers, course/faculty FKs, status lifecycle, list/filters, dashboard Ongoing KPI. No admissions or conflict blocking. |
| Faculty | Partial | P012 Faculty Master: list/search/filters, create/edit, M2M course expertise, activate/deactivate. No faculty code, no User login link, no salary fields. |
| Admissions | Partial | P014 CRUD + P015-B1 fee summary + P015-B2 optional initial payment (Admin/Director). Cancel blocked when payment history exists. Fee-change history on detail (P015-B3). |
| Enquiry conversion to admission | Working | Convert creates Admission and sets enquiry `CONVERTED` atomically (convert roles); optional initial payment when authorized (C27). |
| Fees, payments, dues, receipts | Partial | P015 complete (C26–C30). **P016 COMPLETE (B1–B4A)**. **P017 COMPLETE for R1 development (C33–C48)**: outstanding, installments, follow-ups, unified workspace, dashboard integration. Operational ACTIVE activation still fail-closed. Live MOT cutover still gated. External MOT register **pending**. No refunds. Not production-ready. |
| Expenses and faculty salary | Partial | **P018-BA COMPLETE (C67).** **P019 COMPLETE (C69–C81).** **P020 COMPLETE (C82–C96):** unified finance foundation through BA consolidated acceptance; UF-DIFF-RP deferred. **P021-A ACCEPTED (C97–C98)** security audit only. Production deployment NOT AUTHORIZED. Durable object storage remains production blocker. |
| Revenue dashboard | Partial | **P020 COMPLETE (C92–C96):** Unified Financial Overview + Finance Reports + BA acceptance. P021-A audit complete; remediation pending. |
| Certificates | Stub | Empty app. Not approved to build. |
| Reports | Stub | Empty app. |
| Audit | Stub | Empty app. Enquiry writes are not audited. |
| Automated tests | Partial | Enquiry, shell/branding/auth/dashboard, course, faculty, batch, and admission management tests. Finance/certificates remain light. |
| Global design system | Working | P003 tokens and fonts load on the shell and the auth layout. P004–P006 apply them to shell, branding, and login. |
| Official logo in the UI | Working | P005/P006: original preserved; UI uses `mythri-ojas-logo-256.jpg` via branding config. Shell, offcanvas, and login show the logo. Collapsed chrome uses product initials OJ. |
| Production deploy verified | Not verified | Render config exists. This inspection did not deploy or open the hosted site. |

## Enquiry behavior that is implemented

- Fields: code, candidate name, 10-digit Indian mobile, one course, source, status, remarks, next follow-up time and action, created by, assigned to.
- Statuses: New, Contacted, Follow-up, Interested, Not Interested, Joined/Converted, Closed.
- Sources: Walk-in, Phone, WhatsApp, Website, Social Media, Referral.
- Follow-up actions: Called, WhatsApp, Visit, Email, Other.
- Open statuses require a next follow-up timestamp.
- Terminal statuses for overdue detection: Converted, Closed, Not Interested.
- List filters: name, mobile, code, status, course (including inactive), created_at date range. Sort allowlist. Page sizes 10/20/50 (default 20). Preferred timing filter deferred (B2).
- Follow-up workspace filters: category (due/today/overdue/upcoming/unscheduled), search, status, course, assignee, next-follow-up date range.

## Tests

`apps/enquiries/tests/` covers the mobile validator, code generation, overdue queries, form validation, role limits on Converted, list login, finance view-only, counsellor create, search, follow-up history, and the dashboard overdue panel. Other apps only have empty `tests.py` scaffolds. Django discovered 30 tests, all in the enquiry package.

P002 executed the original 30 enquiry tests. P003 ran the same suite plus three design-system tests: 33 discovered, 33 passed, under `config.settings.test` on Python 3.14.3. The in-memory database was destroyed. Render’s blueprint still requests Python 3.13.9. That interpreter was not used.

P004 ran the same suite plus shell tests on 29 November 2026. `config.settings.test` used SQLite `:memory:` with no database host. `manage.py check --settings=config.settings.test` reported no issues. Pytest discovered 44 tests: 44 passed, 0 failed, 0 skipped. Browser checks used a temporary SQLite file, not the production database. Viewports checked: 320, 375, 390, 768, 1024, 1440, and 1920. No models or migrations were changed.

P005 ran the complete suite on 29 November 2026 before and after branding work. Pre-implementation baseline: 44 passed. Post-implementation: 51 discovered, 51 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps/core/test_branding.py` for branding config, component variants, logo assets, and shell integration. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p005.sqlite3` on `127.0.0.1:8766`, then removed the file and stopped the server. Screenshots: `docs/verification/p005/`. No models, migrations, settings, auth, enquiry, or admission behavior changes.

P006 ran the complete suite on 29 November 2026. Pre-implementation baseline: 51 passed. Post-implementation: 61 discovered, 61 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps/core/test_auth_login.py` for login presentation, CSRF fields, invalid/valid auth, safe `next` handling, protected redirect, and logout. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p006.sqlite3` on `127.0.0.1:8767`, then removed the file and stopped the server. Screenshots: `docs/verification/p006/`. No models, migrations, User model, auth backend, enquiry, or admission behavior changes.

P007 ran the complete suite on 29 November 2026. Pre-implementation baseline: 61 passed. Post-implementation: 71 discovered, 71 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps/core/dashboard.py` and `apps/core/test_dashboard.py`. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p007.sqlite3` on `127.0.0.1:8768`, then removed the file and stopped the server. Screenshots: `docs/verification/p007/`. No models, migrations, auth, enquiry workflow, or admission behavior changes.

P008 ran the complete suite on 29 November 2026. Pre-implementation baseline (including uncommitted P007 work): 71 passed. Post-implementation: 81 discovered, 81 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Enhanced New Enquiry modal presentation; added `apps/enquiries/tests/test_enquiry_create_form.py` and `static/js/enquiry-form.js`. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p008.sqlite3` on `127.0.0.1:8769`, then removed the file and stopped the server. Screenshots: `docs/verification/p008/`. No models, migrations, auth logic, enquiry workflow rules, or admission behavior changes.

P008A checkpoint commit on `feature_1`: `1df9399` covering P007 and P008.

P009 ran the complete suite on 29 November 2026. Pre-implementation baseline: 81 passed. Post-implementation: 95 discovered, 95 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps/enquiries/listing.py` and `apps/enquiries/tests/test_enquiry_listing.py`. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p009.sqlite3` on `127.0.0.1:8770`, then removed the file and stopped the server. Screenshots: `docs/verification/p009/`. No models, migrations, auth logic, enquiry creation behavior, follow-up workflow, or admission behavior changes.

P010 ran the complete suite on 30 November 2026. Pre-implementation baseline: 95 passed. Post-implementation: 108 discovered, 108 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps/enquiries/followups.py`, `enquiry_followup_list` view/template, and `apps/enquiries/tests/test_enquiry_followups.py`. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p010.sqlite3` on `127.0.0.1:8771`, then removed the file and stopped the server. Screenshots: `docs/verification/p010/`. No models, migrations, auth logic, enquiry creation behavior, or admission behavior changes. Existing follow-up POST workflow preserved; dashboard Follow-up links now open the detail modal instead of the POST-only URL.

P010A checkpoint commit on `feature_1`: `147c5d3`.

P011 ran the complete suite on 30 November 2026. Pre-implementation baseline: 108 passed. Post-implementation: 116 discovered, 116 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added Course Master staff UI on existing `Course` fields; `apps/courses/tests/test_course_master.py`. No models or migrations. Screenshots: `docs/verification/p011/`. Enquiry create/edit/follow-up behavior unchanged aside from consuming newly activated courses.

P011A checkpoint commit on `feature_1`: `5945df0`.

P012 ran the complete suite on 1 December 2026. Pre-implementation baseline: 116 passed. Post-implementation: 127 discovered, 127 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `apps.faculty` with `Faculty` model + M2M courses, staff UI, and `apps/faculty/tests/test_faculty_master.py`. Migration `faculty.0001_initial` only (no Course/User schema changes). Browser checks used throwaway SQLite `D:/ojas_ims_preview_p012.sqlite3` on `127.0.0.1:8772`, then removed the file and stopped the server. Screenshots: `docs/verification/p012/`.

P012A checkpoint commit on `feature_1`: `ef66115`.

P013 ran the complete suite on 1 December 2026. Pre-implementation baseline: 127 passed. Post-implementation: 138 discovered, 138 passed, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `Course.course_code`, `Batch` model, B5 numbering, batch staff UI, dashboard Ongoing Batches KPI, and `apps/batches/tests/test_batch_management.py`. Migrations `courses.0003_course_course_code`, `batches.0001_initial`. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p013.sqlite3` on `127.0.0.1:8773`, then removed the file and stopped the server. Screenshots: `docs/verification/p013/`.

P014 ran the complete suite on 1 December 2026. Pre-implementation baseline: 138 passed. Post-implementation (implementation): 147 discovered, 147 passed. P014A acceptance added historical-batch edit coverage: **148 discovered, 148 passed**, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`, no host). Added `Admission` model, B7 numbering, staff UI, enquiry conversion, Director cancel, capacity hard-block (ACTIVE only), dashboard Total/Latest Admissions, and `apps/admissions/tests/test_admission_management.py`. Migration `admissions.0001_initial`. Isolated upgrade from P013 (`batches.0001`) applied cleanly; 8 courses preserved. Browser checks used throwaway SQLite `D:/ojas_ims_preview_p014a.sqlite3` on `127.0.0.1:8775`, then removed. Screenshots: `docs/verification/p014/`. Payments/receipts deferred (B6). PostgreSQL concurrent seat/number allocation not verified (SQLite only).

P014A checkpoint commit on `feature_1`: `27d11b8`.

P015-A (1 December 2026): architecture and approval proposal only. Re-verified `manage.py check` and `makemigrations --check --dry-run` under `config.settings.test` (OK). Full suite: **148 passed**, 0 failed, 0 skipped; SQLite `:memory:`, no host. Spec: `docs/FINANCE_PAYMENT_SPECIFICATION.md`.

P015-B1 (1 December 2026): standard course fee + payment core under C26. Migrations `courses.0004_course_standard_fee`, `admissions.0002_admission_standard_fee_at_admission_and_more`, `finance.0001_initial`. Collect Payment UI; financial services; temporary fee-edit and cancel safeguards. Full suite: **165 discovered, 165 passed**, 0 failed, 0 skipped (`config.settings.test`). Isolated upgrade from P014 (`admissions.0001`) applied cleanly; 8 courses preserved. Browser checks: throwaway `D:/ojas_ims_preview_p015b1.sqlite3` on `127.0.0.1:8776`; screenshots `docs/verification/p015-b1/`. PostgreSQL concurrency not verified. P015-B2 not started.

P015-B1A acceptance (1 December 2026): Re-verified checks/makemigrations, upgrade path (8 courses intact), and full suite **165 passed**. Safeguards confirmed (fee lock, cancel block, payment admin no-delete, collect roles, overpay/idempotency). `git diff --check` clean. Local checkpoint authorized; not pushed.

P015-B2 (1 December 2026): optional initial payment on admission create/convert; dashboard today’s collections + Latest Admissions payment status (C27). No new models/migrations. Full suite: **182 discovered, 182 passed**, 0 failed, 0 skipped (`config.settings.test`). Screenshots: `docs/verification/p015-b2/`. PostgreSQL concurrency not verified. P015-B3 not started.

P015-B2A acceptance (2 December 2026): Re-verified `manage.py check`, `makemigrations --check --dry-run`, fresh migrate (8 courses preserved; last finance migration still `0001_initial`). Full suite **182 passed**, 0 failed, 0 skipped. Safeguards confirmed (fee lock, cancel block, payment admin no-delete, initial-payment dual permission, dashboard finance gate, collection reconciliation). Historical batch attribution recorded as **B18 / proposed P015-B2F** (not implemented). `git diff --check` clean. Local checkpoint authorized; not pushed.

P015-B2F (2 December 2026): `Payment.batch_at_payment` (C28); migration `finance.0002_payment_batch_at_payment`; dashboard uses payment-time batch + unallocated historical; no inferred backfill. Full suite **195 passed**, 0 failed, 0 skipped. Screenshots: `docs/verification/p015-b2f/`. P015-B3 not started.

P015-B2FA acceptance (2 December 2026): Re-verified checks/makemigrations, fresh migrate with `finance.0002`, transfer scenario ₹5,000→Batch A / ₹3,000→Batch B, unallocated reconciliation, snapshot freeze, PROTECT delete, B1 safeguards. Full suite **195 passed**. Viewport screenshots: 320/375/390/1440 (dedicated 768/1024/1920 not re-captured; desktop layout verified at 1440). P021 noted for DB-level snapshot hardening. Local checkpoint authorized; not pushed.

P015-B3 (2 December 2026): Fee-change request/approval (B8 / C29). Migration `finance.0003_fee_change_request`. Counsellor request; Admin/Director approve/reject; no self-approval; one pending per admission; stale + net-paid revalidation; FeeChangeRequest audit history. Full suite: **230 discovered, 230 passed**, 0 failed, 0 skipped (`config.settings.test`). Isolated upgrade from B2FA (`finance.0002`) applied `0003`; 8 courses preserved. Browser checks: throwaway `D:/ojas_ims_preview_p015b3.sqlite3` on `127.0.0.1:8779`; screenshots `docs/verification/p015-b3/` (320/375/390/768/1024/1440/1920). PostgreSQL concurrency not verified.

P015-B3A acceptance (2 December 2026): Re-verified `manage.py check`, `makemigrations --check --dry-run`, upgrade `finance.0002`→`0003` (8 courses intact; constraints present). Synthetic scenarios A–F passed (fee reduction, invalid reduction, fully paid, stale after extra payment, rejection unchanged, fee increase). Full suite **230 passed**, 0 failed, 0 skipped; no pytest warnings reported. Preview DB/server confirmed removed. `git diff --check` clean. Local checkpoint authorized; not pushed. Remaining: B19/P021 DB-level immutability; PostgreSQL concurrency.

P015-B4 (2 December 2026): Controlled payment reversal (C30). Migration `finance.0004_payment_reversal_metadata`. Director-only `reverse_payment`; original payment facts frozen; dashboard gross/adjustments/net reporting distinct from valid POSTED collections. Full suite: **251 discovered, 251 passed**, 0 failed, 0 skipped (`config.settings.test`). Screenshots: `docs/verification/p015-b4/`. Preview throwaway DB removed. No commit/push. Waiting for P015-B4A.

P015-B4A acceptance (2 December 2026): Re-verified `manage.py check`, `makemigrations --check --dry-run`, fresh migrate through `finance.0004`, upgrade `finance.0003`→`0004` (reversal fields + `finance_payment_reversal_metadata_consistent`). Scenarios A–G passed via `test_payment_reversal`. Valid POSTED collections meaning preserved; gross/adjustments/net distinct. Port 8780 free; preview DB removed. Acceptance suite: **251 discovered, 251 passed**, 0 failed, 0 skipped in 8.84s with forced `DJANGO_SETTINGS_MODULE=config.settings.test` (sqlite `:memory:`). B4A also fixed `reverse_payment` locking to `select_for_update(of=("self",))` after a misconfigured shell (`config.settings.local`) briefly exercised PostgreSQL and exposed nullable outer-join `FOR UPDATE` errors — do not treat that mis-run as the acceptance baseline. Local checkpoint authorized; **not pushed**. P015 **implementation complete** for R1 scope (B1–B4). P015 **not production-ready** (PostgreSQL concurrency, B19/P021, UAT, receipts/refunds open).

P016-A (2 December 2026): Official MOT receipt **architecture only**. Created `docs/PAYMENT_RECEIPT_SPECIFICATION.md`.

P016-B1 (2 December 2026): Receipt foundation under **C31**. Migration `finance.0005_receipt_mot_numbering` seeds `ReceiptSequence` next=20270. `create_official_receipt` allocates MOT in-TX (not wired to `record_payment`). Admin readonly. Print roles Director/Admin/Finance helper only. External receipt-register collision **pending**.

P016-B1A acceptance (2 December 2026): Re-verified checks/makemigrations, upgrade `finance.0004`→`0005` (sequence seeded; 0 historical receipts). Scenarios A–I passed (first MOT20270, subsequent, idempotent init, duplicate reject, rollback, calendar/FY continuity, MOT100000 expansion, collision detect). Full suite **270 discovered, 270 passed**, 0 failed, 0 skipped (`config.settings.test`). External MOT register still **pending** (local checkpoint allowed; live allocation gated). Local checkpoint authorized; **not pushed**.

P016-B2 (2 December 2026): Auto MOT issuance inside `record_payment` when `receipt_issuance_is_active()` (disabled by default; synthetic path for tests). Cutover settings: ENABLED / EXTERNAL_REGISTER_VERIFIED / VOID_INTEGRATION_READY / SYNTHETIC_ALLOWED. Idempotent retries do not backfill. Temporary reverse block when ISSUED receipt exists (until B4). Payment history shows MOT or “No official receipt”. Suite: **284 discovered, 284 passed**. Screenshots: `docs/verification/p016-b2/`. Preview DB/server removed. Live issuance still gated.

P016-B2A acceptance (2 December 2026): Re-verified branch `feature_1` @ `429c984` (P016-B1A). `manage.py check` OK; `makemigrations --check --dry-run` no changes; no new B2 schema. Fresh/upgrade path `finance.0004`→`0005` seeds MOT next=20270 with **0** historical receipts. Scenarios A–L covered by `test_receipt_issuance` (+ foundation numbering). Full suite **284 discovered, 284 passed**, 0 failed, 0 skipped (`DJANGO_SETTINGS_MODULE=config.settings.test`). Port 8781 clear; preview SQLite removed. External MOT register still **pending**. Local checkpoint authorized; **not pushed**.

P016-B3 COMPLETE (2 December 2026): A5 Student Copy receipt detail/print + ReportLab PDF (`reportlab==5.1.3`). Shared presentation service; Indian INR grouping + amount-in-words; FreeSans PDF fonts with verified ₹ rendering; approved contact block (Ananthapur) frozen by `receipt-v1`; no GSTIN/CIN/PAN/signature. VOID presentation supported (auto-VOID still B4). Implementation checkpoint: **`3148db6`** (42 files; parent P016-B2A `8b49b75`). Live issuance still gated.

P016-B3A acceptance (2 December 2026): Re-verified existing commit `3148db6` (no amend/reset; no duplicate implementation commit). Scope limited to receipt presentation/PDF/fonts/tests/docs/verification — no unauthorized business-logic or migration changes. `manage.py check` OK; `makemigrations --check` no changes; fresh migrate seeds MOT next=20270 with 0 receipts. Full suite **305 discovered, 305 passed**, 0 failed, 0 skipped. Scenarios A–R accepted (synthetic). FreeSans provenance: GNU FreeFont TTF 20120503 + GPL COPYING in-repo. Branding limitation: contact address/phone/email/website frozen by `receipt-v1` config (not Receipt columns); company/centre remain snapshotted. Preview DBs/servers confirmed removed. **Not pushed**. Docs acceptance commit `8a3633c`.

P016-B4 COMPLETE (2 December 2026): Automatic official receipt VOID inside Director `reverse_payment`. Same TX; lock order admission→payment→receipt (no sequence lock). Controlled `_allow_official_void_transition` on `Receipt.save`; public VOID endpoint not exposed. Temporary B2 ISSUED reverse guard removed. Reverse UI + payment history VOID-aware; existing VOID HTML/PDF reused. No schema migration. Evidence: `docs/verification/p016-b4/`.

P016-B4A acceptance (2 December 2026): Re-verified HEAD parent `8a3633c`. Scope limited to B4 VOID/reverse + responsive containment CSS + docs/tests/evidence. No schema migration. Full suite **332 discovered, 332 passed**. Scenarios A–S + e2e lifecycle passed (synthetic). Browser viewports 320–1920 verified on reverse / history / VOID detail. `RECEIPT_VOID_INTEGRATION_READY` default **False → True** (functional readiness only; ENABLED and EXTERNAL remain False). External MOT register **pending**. PostgreSQL concurrency **unverified**. Local checkpoint authorized; **not pushed**. P016 development complete for R1 scope; **not production-ready** for live MOT. Checkpoint commit **`bb39a73`**.

P017-A (2 December 2026): Fee dues / installment / follow-up **architecture only**. Created `docs/FEE_DUES_FOLLOWUP_SPECIFICATION.md`; recorded **C33** (FD-01…11) and Decision Register **D-P017-01…17**. No models, migrations, views, templates, or app code. Baseline suite re-run: **332 passed**.

P017-B1 (2 December 2026): Outstanding Fee Management. Dedicated Fee Dues workspace in `apps.finance` (`fee_dues_list`, `fee_dues.py`, template, sidebar). Authoritative outstanding via existing `annotate_financials` / POSTED-only paid. Summary cards on full pending-fee population; search/filters/sort/pagination; View Admission + Collect Payment reuse; `can_view_fee_dues`. No schedule/follow-up models; no migrations; dashboard dues KPI unchanged. Decision register **D-P017-01…17** recorded as **C34**. Pre-implementation baseline: **332** collected. Post-implementation suite: **359 discovered, 359 passed**, 0 failed, 0 skipped (`config.settings.test`). New: `apps/finance/tests/test_fee_dues.py` (27). Screenshots: `docs/verification/p017-b1/`.

P017-B1A acceptance (2 December 2026): Re-verified branch `feature_1` @ parent `bb39a73` (P016-B4A). Scope limited to Fee Dues listing + docs/tests/nav/permissions/typography helper. `manage.py check` OK; `makemigrations --check --dry-run` no changes; no new models. Scenarios A–X passed via `test_fee_dues`. End-to-end A/B/C collect+reverse reconciliation passed (46000/23000/23000 → after collect 31000/15000/16000 → after reverse restored). Query list materialization: 1 SQL for 3 and 23 pending rows (no N+1). View query budget covered by automated test (10 queries for 5 rows). Shared permission diff additive only (`can_view_fee_dues`); collect/reverse/print unchanged. Dashboard Dues Follow-ups remains unavailable. Evidence: `docs/verification/p017-b1/` (320–1920 + offcanvas). Preview artifacts removed. Full suite **359 passed**. Receipt settings files unchanged. Local checkpoint **`c3d6700`** pushed to `origin/feature_1`. P017-B1 development complete; P017 module not complete (B2–B4 remain).

P017-B2.1 (2 December 2026): Fee Schedule Database Foundation. Models `FeeSchedule` / `FeeInstallment` in `apps.finance`; `FeeScheduleStatus`; additive `finance.0006_fee_schedule_foundation`; read-only admin; permission helpers unwired; no UI/URLs/allocation services. Baseline = snapshots + `baseline_last_payment` (PaymentAllocation deferred B2.3). Review = header metadata independent of lifecycle. Pre-impl baseline: **359** collected (B1A). Model tests: **25 passed** (`test_fee_schedule_models`). Isolated disposable SQLite upgrade `0005→0006` preserved seeded Admission/Payment; schedules empty. Fresh migrate OK. Full suite **384 discovered, 384 passed**, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`). Neon/production **not** migrated. Receipt settings files unchanged.

P017-B2.1A acceptance (2 December 2026): Re-verified branch `feature_1` @ parent `c3d6700` (P017-B1A). Scope limited to schedule/installment models, migration `0006`, read-only admin, choices/permission helpers, model tests, docs. `manage.py check` OK; `makemigrations --check --dry-run` no changes. Scenarios A–X re-verified. DB constraints independently enforced (second ACTIVE IntegrityError; zero installment amount IntegrityError). Isolated upgrade with synthetic partial/full/reversed+VOID receipt/fee-change/batch attribution: counts preserved; schedules empty; outstanding still authoritative without schedules. Fresh migrate OK. Full suite **384 passed**. Receipt `.env` keys absent → base defaults ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False; tests use `:memory:`. **Baseline payment membership remains interim** (`baseline_last_payment` PK boundary) — operational ACTIVE schedule exposure must stay fail-closed until PaymentAllocation (B2.3). Local checkpoint **`324e269`**; **not pushed**.

P017-B2.2 (2 December 2026): Draft fee schedule configuration services + UI. `apps/finance/fee_schedules.py` create/revise draft; fail-closed `activate_fee_schedule` / `schedule_activation_is_ready()` (PaymentAllocation missing → permanently blocked). Forms/formset + views/URLs; Fee Dues + admission detail integration; version history; disabled Activate control. No new migration. No PaymentAllocation. Payments/reversals unchanged with drafts present. Pre-impl baseline **384**.

P017-B2.2A acceptance (3 December 2026): Re-verified parent `324e269` (B2.1A). Scope = draft services/UI/permissions/tests/docs/evidence only. Scenarios A–AD + supplemental stale-version/e2e/zero-fee/finance-deny/whitespace-past-reason/director-activate-reject passed (`test_fee_schedule_config`, **37**). Activation fail-closed (service + POST + Director). No new migration; `makemigrations --check` clean. Full suite **421 discovered, 421 passed**. Browser evidence 320–1920 retained under `docs/verification/p017-b2-2/`. Receipt: base VOID_READY default True; test module forces False; VOID reverse tests override True. Neon untouched. Local checkpoint authorized; **not pushed**. Do not start B2.3 until asked.

P017-B2.3 (3 December 2026): Baseline payment identity + FIFO allocation. Models `FeeScheduleBaselinePayment` / `PaymentAllocation`; migration `finance.0007_fee_schedule_baseline_and_payment_allocation`; services in `fee_allocation.py`; atomic `record_payment` integration; read-only admin; activation still fail-closed (`schedule_activation_is_ready` False pending B2.4). Pre-impl baseline **421**. New tests `test_fee_allocation.py` (35). Full suite **456 discovered, 456 passed**, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`). Isolated upgrade `0006→0007` preserved Payment/FeeSchedule/FeeInstallment; new tables empty. Evidence: `docs/verification/p017-b2-3/`. Neon untouched. Receipt settings unchanged.

P017-B2.3A acceptance (3 December 2026): Re-verified parent HEAD `6c2b0fc` (B2.2A) and B2.1A `324e269`. Branch `feature_1...origin/feature_1 [ahead 2]` before checkpoint. Scenarios **A–AH** + end-to-end FIFO + receipt regression passed (`test_fee_allocation`, **35**). Fresh migrate + upgrade `0006→0007` OK (new tables empty, no backfill). Full suite **456 discovered, 456 passed**. Activation fail-closed. No new operational UI (full seven-width re-check not required). Receipt defaults unchanged (ISSUANCE False, EXTERNAL False, VOID_READY True, SYNTHETIC False). Neon untouched. Local checkpoint authorized; **not pushed**.

P017-B2.4 (3 December 2026): Reconciliation Option A + `FeeScheduleReviewEvent` + migration `0008` + activation snapshots + enhanced stale guard + empty zero-outstanding replacement drafts + Director/Admin review workspace. Pre-impl baseline **456**. New `test_fee_reconciliation.py` (**17**). Full suite **473 discovered, 473 passed**. Operational activation remains fail-closed (`schedule_activation_is_ready` False). Neon untouched. Receipt settings unchanged.

P017-B2.4A acceptance (3 December 2026): Re-verified HEAD parent `811e627` (B2.3A). Fresh + upgrade `0007→0008` evidence under `docs/verification/p017-b2-4/`. Scenario AY seven-width (320–1920) browser evidence + interactions (Director/Admin OK; Counsellor review 403). UI fixes: review prepare now exposes mandatory revision reason; empty replacement formset `min_num=0`. Full suite **473 passed**. Local checkpoint authorized; **not pushed**. Do not start B2.5 until explicit approval.

P017-B2.5 (3 December 2026): Installment balances / due-today / overdue / aging (**OD01–OD22** / **C39**). `fee_installments.py`; Fee Dues scheduled cards/aging/filters; admission/schedule installment views; additive `finance.0009` draft-basis watermarks (payment any-status + FCR + review frontiers; legacy NULL fail-closed). Operational ACTIVE remains fail-closed. Pre-impl baseline **473**. Evidence: `docs/verification/p017-b2-5/`.

P017-B2.5A acceptance (3 December 2026): Re-verified HEAD parent `0430316` (B2.4A). Fresh + upgrade `0008→0009` JSON evidence; legacy drafts stale (not silently freshened). Portfolio A–E + six-event E2E + A–CO matrix PASS. Full suite **519 discovered, 519 passed**, 0 failed, 0 skipped (`config.settings.test`, SQLite `:memory:`). Seven-width CM evidence retained. Receipt base defaults unchanged (ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False). Neon/.env untouched. Activation still blocked. Local checkpoint authorized; **not pushed**.

P017-B2A acceptance (3 December 2026): Consolidated installment lifecycle acceptance on parent `e7b58c8` (B2.5A). Fresh + sequential `0006–0009` migration evidence; E2E A–F + activation guard in `test_p017_b2a_acceptance.py`; full suite **528 discovered, 528 passed**. Functional + local technical acceptance **PASS**. PostgreSQL concurrency **NOT EXECUTED**. Operational activation authorization **NOT GRANTED**; gate remains BLOCKED. Live MOT BLOCKED. Evidence: `docs/verification/p017-b2a/`. Follow-ups B3 / dashboard B4 not started. Local checkpoint authorized; **not pushed**.

P017-B3.1 (3 December 2026): Fee follow-up database foundation. Models `FeeFollowUp` / Interaction / AssignmentHistory / ClosureRequest / ReopenReview / Sequence; choices FU01–FU12 as **C41**; permission helpers; read-only admin; additive `finance.0010_fee_followup_foundation`. No services/UI/routes. Fresh + upgrade migration evidence; synthetic §43 representation tests. Full suite **546 discovered, 546 passed**. Evidence: `docs/verification/p017-b3-1/`.

P017-B3.1A acceptance (4 December 2026): Re-verified B2A checkpoint `b4d51eb`. Fresh + upgrade `0009→0010` preserved financial counts; zero fabricated follow-up rows. Complete A–BR matrix PASS (database foundation). Narrow calendar-stability fix in B2A acceptance tests (`_business_today` freeze to AS_OF). Full suite **546 discovered, 546 passed**, 0 failed, 0 skipped. Receipt base ISSUANCE/EXTERNAL/SYNTHETIC False; VOID_READY True. Activation BLOCKED; live MOT BLOCKED; Neon/.env untouched. Local checkpoint authorized; **not pushed**. Do not start B3.2 until explicit approval.

P017-B3.2 (4 December 2026): Fee follow-up operations — `fee_followups.py` services, `FeeFollowUpChangeEvent` + `finance.0011`, forms/views/URLs, Fee Dues create/view links. FC01–FC05 / C42. Migration fresh + upgrade 0011 evidence; seven-width browser screenshots; `test_fee_followup_operations.py` (29) + full suite **575 discovered, 575 passed**. Parent HEAD `c9af986` (B3.1A). Evidence: `docs/verification/p017-b3-2/`.

P017-B3.2A acceptance (4 December 2026): Re-verified B3.1A `c9af986`. A–EZ matrix (156) PASS; E2E A–F + rollback PASS; fresh/upgrade `0011` PASS; 42 seven-width screenshots inspected (0 overflow); Fee Dues query budget 67; full suite **575 passed**. Receipt base ISSUANCE/EXTERNAL/SYNTHETIC False; VOID_READY True. Activation BLOCKED; live MOT BLOCKED; Neon/.env untouched. Local checkpoint authorized; **not pushed**. Do not start B3.3 until explicit approval.

P017-B3.3 (4 December 2026): Communication interactions and payment promise management (FP01–FP12 / C43). Additive `finance.0012_fee_followup_promise_baseline_and_corrections`; services `fee_followup_interactions.py`; interaction/cancel/correction forms and views; detail UI promise + history panels.

P017-B3.3A acceptance (4 December 2026): Re-verified B3.2A `dbe1dd4` and 575-test baseline. Schema review of actual `0012` ACCEPTED (no extras). Fresh/upgrade migration evidence PASS; A–HG + ADD-01…08; E2E A–I; 77 seven-width screenshots (0 overflow); ORM detail budget ≤25; full suite **594 discovered, 594 passed**. Settlement timing limitation and PostgreSQL concurrency remain explicit. Receipt base ISSUANCE/EXTERNAL/SYNTHETIC False; VOID_READY True. Activation BLOCKED; live MOT BLOCKED; Neon/.env untouched. Local checkpoint authorized; **not pushed**. Do not start B3.4 until explicit approval.

P017-B3.4 (4 December 2026): Manual closure, automatic settlement, reopened outstanding (**CL01–CL23**, **SR01–SR04**, **TC01–TC07** / **C44**). Additive `finance.0013_fee_followup_closure_reopen_lifecycle`; services `fee_followup_lifecycle.py` + payment/reversal/fee-change hooks; direct fee gates; focused closure/reopen UI.

P017-B3.4A acceptance (4 December 2026): Re-verified B3.3A `d783f03` and 594-test baseline. Migration `0013` inventory ACCEPTED (22 AddField, 2 AlterField, 6 indexes, 0 CreateModel, 0 data migration, TC01–TC07). Fresh/upgrade PASS; A–JZ + TC + E2E A–N + mandatory §11 financial chain PASS; 98 seven-width screenshots (0 overflow); full suite **655 discovered, 655 passed**. Receipt base ISSUANCE/EXTERNAL/SYNTHETIC False; VOID_READY True. Activation BLOCKED; live MOT BLOCKED; Neon/.env untouched. Local checkpoint authorized; **not pushed**. Do not start B3.5 until explicit approval.

P017-B3.5 / B3A (4 December 2026): Unified Fee Dues workspace + consolidated acceptance (**C45–C46**). Parent B3.4A `119812a`; B3A checkpoint `d441829`. Full suite **677 passed**. Evidence: `docs/verification/p017-b3-5/`, `docs/verification/p017-b3a/`.

P017-B4 (4 December 2026): Fee Dues dashboard integration (**DB01–DB12** / **C47**). Assembler `apps/core/dashboard_fee_dues.py`; Action Due follow-up filter; no migration (`0013` latest). Full suite **689 passed** (+12). Browser: 8×7 = **56** combinations, **0** overflow. Evidence: `docs/verification/p017-b4/`.

P017-B4A acceptance (4 December 2026): Final consolidated P017 acceptance (**C48**). ORM N+1 eliminated in shared due/portfolio helpers (dashboard 25 queries at N=10…1000; Fee Dues list 71→21). Full suite **690 passed**. Browser re-verified 56/0. Local checkpoint authorized; **not pushed**. P017 complete for R1 development. Do not start P018 until authorized. Not production-ready.

P018-A (4 December 2026): Expense Management **architecture only**. Verified P017-B4A checkpoint `b230f9d` (690 passed; ORM gate 25 queries at N=10…1000). Recorded **C49** (EX01–EX22). Created `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md`, `EXPENSE_DATA_MODEL_PROPOSAL.md`, `EXPENSE_SECURITY_PERMISSION_MATRIX.md`, `EXPENSE_IMPLEMENTATION_PLAN.md`; evidence `docs/verification/p018-a/`. No expense models, migrations, routes, templates, seeds, or payments. Centre master gap documented (EX18). Recommend finance-app placement (not approved for code). P018-B1 not started.

P018-B1 (5 December 2026): Expense Category Master under **C50**. Migration `finance.0014_expense_category`; services/forms/views/templates; Expenses sidebar; permissions Dir/Admin manage, Manager/Finance view; suite **712 passed**; browser 56/0; category list ORM 4–5 queries at N=0…1000. No production seeds. No Expense transactions. Centre foundation deferred to before B2. Evidence: `docs/verification/p018-b1/`. Uncommitted with P018-A docs.

P018-B3/B3A acceptance (5 December 2026): Expense approval under **C57–C58**. Migration `finance.0016_expense_approval_foundation`; `ExpenseApprovalHistory` + denorm fields + `submission_version`; withdraw/approve/reject/reopen/cancel unpaid approved; self-decision block. Full suite **794 passed**; browser **84/0**; matrix **160/160**. No `ExpensePayment`; D-P018-13 deferred. **P018-B4 not started.** Evidence: `docs/verification/p018-b3a/`. Local checkpoint authorized; not pushed.

P018-B4/B4A acceptance (5 December 2026): Expense payments under **C59–C60**. Migration `finance.0017_expense_payment_foundation`; suite **814**; browser **112/0**; matrix **200/200**. Evidence: `docs/verification/p018-b4a/`.

P018-B5/B5A acceptance (5 December 2026): Recurring expense management under **C61–C62**. Migration `finance.0018_recurring_expense_foundation`; `RecurringExpenseSequence` + `RecurringExpense` + `RecurringExpenseOccurrence` + `RecurringExpenseChangeHistory`; `REC-YYYY-####`; manual generate → DRAFT Expense; skip/pause/resume; no scheduler. Full suite **835 passed**; browser **98/0**; matrix **287/287**. Evidence: `docs/verification/p018-b5a/`. Local checkpoint authorized; not pushed. Durable object storage remains production blocker.

P018-B6/B6A acceptance (6 December 2026): Advanced expense register and financial reports under **C63–C64**. Read-only reporting services `expense_reports.py` / `expense_report_periods.py`; Reports workspace; metric dictionary; no new migration (schema remains `finance.0018`). Full suite **845 passed**; browser **112/0**; matrix **230/230**; E2E A–T. Historical as-of payable reconstruction deferred. Evidence: `docs/verification/p018-b6a/`. Local checkpoint authorized; not pushed.

P018-B7/B7A acceptance (6 December 2026): Dashboard expense integration under **C65–C66**. Assembler `expense_dashboard.py` merged into Operations Dashboard after Fee Dues; reuses B6 helpers; Counsellor section hidden; no new migration. Matrix **220/220**; E2E A–T; browser **112/0**. Evidence: `docs/verification/p018-b7a/`. Local checkpoint authorized; not pushed.

P018-BA consolidated acceptance (6 December 2026): **C67**. Cross-phase evidence inventory A→B7A; matrix **≥300**; E2E A–Y including mandatory ₹47,300 financial scenario; browser **196**; schema remains `finance.0018`. **P018 EXPENSE MANAGEMENT DEVELOPMENT ACCEPTED. PRODUCTION DEPLOYMENT NOT AUTHORIZED.** Evidence: `docs/verification/p018-ba/`.

P019-A (6 December 2026): Faculty Compensation **architecture only**. Verified P018-BA checkpoint `ac3ab3b` (suite **862**). Recorded **C68** (FC01–FC22 + D-P019-01…20). Created faculty compensation specs; evidence `docs/verification/p019-a/`.

P019-B1/B1A (6 December 2026): Faculty Compensation **configuration** under **C69–C70**. Migration `finance.0019_faculty_compensation_agreement_foundation`; services/forms/views/templates; FCA on activate; Centre-scoped; EX20 preserved. Evidence: `docs/verification/p019-b1/` + `p019-b1a/`.

P019-B2/B2A (6 December 2026): Faculty Compensation **entitlement drafting** under **C71–C72**. Migration `finance.0020_faculty_compensation_entitlement_foundation`; FIXED/PERCENT calc; FCE on submit; draft/submit/withdraw; Centre-scoped; no approve/payout. Suite **888**; browser **70/0/0**. Evidence: `docs/verification/p019-b2/` + `p019-b2a/`.

P019-B3/B3A (6 December 2026): Faculty Compensation **entitlement approval** under **C73–C74**. Migration `finance.0021_faculty_compensation_entitlement_approval`; Dir/Admin approve/reject; no self-approval; reopen; cancel unpaid approved; no payouts. Suite **898**; browser **70/0/0**. Evidence: `docs/verification/p019-b3/` + `p019-b3a/`.

P019-B4/B4A (6 December 2026): Faculty Compensation **payouts & reversals** under **C75–C76**. Migration `finance.0022_faculty_compensation_payout_foundation`; FCPAY; partial/full; Director reverse; EX20 preserved. Suite **907**; browser **98/0/0**. Evidence: `docs/verification/p019-b4/` + `p019-b4a/`.

P019-B5/B5A (6 December 2026): Faculty Compensation **register + financial reports** under **C77–C78**. No new migration (schema remains `finance.0022`); obligations/valid/gross/reversal metrics; outstanding register; batch contribution not net profit; historical as-of deferred; EX20 preserved. Suite **916**; browser **112/0/0**. Evidence: `docs/verification/p019-b5/` + `p019-b5a/`.

P019-B6/B6A (6 December 2026): Faculty Compensation **dashboard strip** under **C79–C80**. Assembler `faculty_compensation_dashboard.py`; wired after Expense Overview; reuses B5 helpers; EX20 read-only; no new migration. Matrix **150**; E2E A–O; browser **84/0/0**; ORM flat helper **29** / dashboard **114**. Evidence: `docs/verification/p019-b6/` + `p019-b6a/`.

P019-BA (6 December 2026): Faculty Compensation **consolidated acceptance ACCEPTED (C81)**. Matrix **310**; E2E A–Y; browser **196/0/0**; suite **929**. Schema freeze `finance.0022`. Evidence: `docs/verification/p019-ba/`. **P019 Faculty Compensation Management development accepted. Production deployment NOT AUTHORIZED.**

P020-A (6 December 2026): Unified Financial Integration **architecture ACCEPTED (C82–C83)**. FI01–FI25; matrix **60/60**. Evidence: `docs/verification/p020-a/`. Schema freeze `finance.0022`.

P020-B1/B1A (6 December 2026): Unified financial reporting **foundation ACCEPTED (C84–C85)**. Matrix **120**; E2E A–O; evidence `docs/verification/p020-b1/` + `p020-b1a/`.

P020-B2/B2A (6 December 2026): Unified financial **activity & reversals ACCEPTED (C86–C87)**. `unified_financial_activity.py`; gross/valid/rev/net; UF-OUT-VALID / UF-DIFF-CO / UF-DIFF-NET; matrix **180**; E2E A–T; evidence `docs/verification/p020-b2/` + `p020-b2a/`. Schema `finance.0022`.

P020-B3/B3A (6 December 2026): Unified financial **current receivables & payables ACCEPTED (C88–C89)**. `unified_financial_balances.py`; UF-STU-RECV partition; vendor/reimb/FC payables; UF-PAY-TOTAL; pending/retro/recurring excluded; UF-DIFF-RP deferred; matrix **200**; E2E A–Y; evidence `docs/verification/p020-b3/` + `p020-b3a/`. Schema `finance.0022`.

P020-B4/B4A (6 December 2026): Unified financial **Centre-wise reporting ACCEPTED (C90–C91)**. `unified_financial_centres.py`; Centre comparison; FI17 Centre-sliced student unavailable; matrix **180**; E2E A–Y; evidence `docs/verification/p020-b4/` + `p020-b4a/`. Schema `finance.0022`.

P020-B5/B5A (6 December 2026): Executive dashboard + Financial Action Centre **ACCEPTED (C92–C93)**. Matrix **200**; browser **112**. Schema `finance.0022`.

P020-B6/B6A (6 December 2026): Consolidated reports + exact drill-downs **ACCEPTED (C94–C95)**. Matrix **220**; browser **126**; suite **1022**. Schema `finance.0022`.

P020-BA (6 December 2026): Final consolidated acceptance **ACCEPTED (C96)**. Matrix **400**; E2E A–AH; browser **196**; schema `finance.0022`. Evidence: `docs/verification/p020-ba/` + final P020/P021 readiness docs. **P020 COMPLETE** for R1 development.

P021-A (6 December 2026): Security architecture / threat model / baseline audit **ACCEPTED (C97–C98)**. Documentation + findings register; no remediation code; schema remains `finance.0022`. Evidence: `docs/verification/p021-a/` + `docs/P021_*.md`.

P021-B1/B1A (7 December 2026): Authentication, password and session security **ACCEPTED (C99–C100)**. `LoginThrottle` (`accounts.0002`); password min 15 / max 256; idle 30m / absolute 12h; admin parity. Matrix **153**; E2E A–T; browser **70**; suite **1049**. Evidence: `docs/verification/p021-b1/` + `docs/P021_B1_AUTH_SECURITY_SPECIFICATION.md`.

P021-B2/B2A (7 December 2026): RBAC / object authorization **ACCEPTED (C101–C102)**. Dashboard domain gate; finance admin business permissions; scoped expense routes. Matrix **238**; E2E A–Y; browser **112**; suite **1057**. Evidence: `docs/verification/p021-b2/`.

P021-B3/B3A (7 December 2026): Centre isolation / reporting security **ACCEPTED (C103–C104)**. F-AUTHZ-02 + F-OBJ-01 Centre remainder remediated; FI17 preserved. Matrix **280**; E2E A–AD; browser **140**; suite **1066**. Evidence: `docs/verification/p021-b3/`.

P021-B4/B4A (7 December 2026): Financial integrity **ACCEPTED for development gates (C105–C106)**. F-FIN-02 remediated; F-FIN-01 partial; F-PG-01 OPEN. Matrix **325**; browser **126**; suite **1075**; `finance.0023`. Evidence: `docs/verification/p021-b4/`.

P021-B5/B5A (7 December 2026): Private files / receipt delivery / sensitive-data protection **ACCEPTED for development gates (C107–C108)**. F-FILE-02 remediated; F-FILE-01 application-level remediated; durable production storage PENDING; F-PG-01 OPEN. Matrix **272**; browser **112**; suite **1087**; schema unchanged. Evidence: `docs/verification/p021-b5/`.

P021-B6/B6A (7 December 2026): Application / production / operational security **ACCEPTED for development gates (C109–C110)**. F-HDR-02 app HSTS remediated (deploy verify PENDING); F-LOG-01 LOGGING remediated (shipping PENDING); F-HDR-01 CSP-RO partial; F-PG-01 OPEN; F-FILE-01 prod PENDING. Matrix **316**; browser **126**; suite **1096**; schema unchanged. Evidence: `docs/verification/p021-b6/`.

P021-BA (7 December 2026): Consolidated security acceptance **ACCEPTED (C111)**. Traceability + findings + threat/attack-surface reconciliation; PDF visual raster; matrix **230**; browser **238/0/0**; suite **1097**; schema unchanged `finance.0023`. **P021 COMPLETE** (application-level). Infra blockers remain OPEN. Evidence: `docs/verification/p021-ba/` + consolidated `docs/P021_*.md`. **Ready for P022 isolated UAT entry. Production deployment NOT AUTHORIZED.**

P022-A (8 December 2026): UAT planning, business requirements RTM, scenario catalogue (~565 planned), financial reconciliation specification, defect/sign-off processes, isolated `config.settings.uat` + fail-closed `common.uat_safety` + synthetic seed/reset/cleanup **ACCEPTED (C112 / D-P022-01…04)**. Environment smoke **30/30**; browser smoke **49/0/0**; suite **1101** (+4 UAT safety tests vs P021-BA **1097**); schema unchanged `finance.0023`. Business scenarios **NOT EXECUTED**. Evidence: `docs/verification/p022-a/` + `docs/P022_*.md`. **Ready for P022-B1. Production deployment NOT AUTHORIZED.**

P022-B1/B1A (8 December 2026): Institute operations UAT technical execution **ACCEPTED (C113 / D-P022-05 IO01–IO40)**. Scenario inventory reconciled (**565** catalogue; **165** B1). Suite **1110** (+9). Browser **140/0/0**. Human business sign-off **PENDING**. Evidence: `docs/verification/p022-b1/` + `docs/P022_B1_*.md`. **Ready for P022-B2. Production deployment NOT AUTHORIZED.**

P022-B2/B2A (8 December 2026): Student finance UAT technical execution **ACCEPTED (C114 / D-P022-06 SF01–SF50)**. B2 scenarios **165 PASS**. Financial recon sample variance **0.00**. Browser **147/0/0**. Synthetic receipt PDF evidence retained. Schema unchanged `finance.0023`. Human business sign-off **PENDING**. Evidence: `docs/verification/p022-b2/` + `docs/P022_B2_*.md`. **Ready for P022-B3. Production deployment NOT AUTHORIZED.**

P022-B3/B3A (10 December 2026): Expense, recurring expense, and faculty compensation UAT technical execution **ACCEPTED (C115 / D-P022-07 EF01–EF50)**. B3 scenarios **120 PASS**. Letter overlays **41 PASS**, non-additive. Financial recon variance **0.00**. EX20 separation preserved. Browser **182/0/0**. Suite **1126** (+7 vs B2 **1119**). Schema unchanged `finance.0023`. Human business sign-off **PENDING**. Evidence: `docs/verification/p022-b3/` + `docs/verification/p022-b3a/` + `docs/P022_B3_*.md`. **Ready for P022-B4. Production deployment NOT AUTHORIZED.**

P022-B4/B4A (10 December 2026): Unified financial reporting and management UAT technical execution **ACCEPTED (C116 / D-P022-08 / D-P022-09)**. UFIN scenarios **50 TECHNICAL PASS**. Financial recon variance **0.00**. EX20 separation and Centre scope compatibility preserved. Representative browser **21/0/0**. Suite **1128** (+2 vs B3 **1126**). Schema unchanged `finance.0023`. Deferred noncritical verification recorded separately. Human business sign-off **PENDING**. Evidence: `docs/verification/p022-b4/` + `docs/P022_B4_*.md`. **Ready for P022-B5. Production deployment NOT AUTHORIZED.**

P022-B5/B5A (10 December 2026): Usability, security and operational UAT technical execution **ACCEPTED (C117 / D-P022-10)**. AUTH **25** and UX **20** TECHNICAL PASS. Representative CENTRE checks passed. Browser **27/0/0**. B5-D01 KPI wrapping corrected. Focused regression **31 passed**. Accepted B4 full regression **1128** reused. Schema unchanged `finance.0023`. Human business sign-off **PENDING**. Evidence: `docs/verification/p022-b5/` + `docs/P022_B5_*.md`. **Ready for P022-BA. Production deployment NOT AUTHORIZED.**

P022-BA (10 December 2026): Consolidated UAT technical acceptance **ACCEPTED (C118 / D-P022-11)**. Catalogue **565** unique identities, **565 TECHNICAL PASS**. Reconciliation variance **0.00**. EX20 and Centre scope preserved. Smoke passed. Full regression collected **1133**, exit code **0**. Schema unchanged `finance.0023`. Human business acceptance **PENDING REVIEW**. Evidence: `docs/verification/p022-ba/` + `docs/P022_BA_*.md`. **P023 prerequisites documented. Production deployment NOT AUTHORIZED.**

P023-A (10 December 2026): Render and Neon free-tier deployment configuration **PREPARED (C119 / D-P023-01)**. Build no longer migrates automatically. Health check is `/health/live/`. Production requires PostgreSQL with SSL. Private uploads stay disabled until durable storage exists. Operational MOT issuance remains disabled. Human business acceptance **PENDING REVIEW**. Guide: `docs/P023_RENDER_NEON_DEPLOYMENT_GUIDE.md`. **Not pushed, migrated, or deployed. Operational production use NOT AUTHORIZED.**

P013A acceptance (1 December 2026): `manage.py check` and `makemigrations --check --dry-run` under `config.settings.test` OK. Fresh isolated upgrade path applied `courses.0003` seed backfill (PY/JA/FS/SE/SP/MS/TA/CL) then `batches.0001_initial` with relationships preserved. Full suite: **138 passed**, 0 failed, 0 skipped. SQLite collision retries and IntegrityError retry path covered; PostgreSQL concurrent-create uniqueness remains a remaining verification requirement (not claimed from SQLite alone). Browser checks used throwaway SQLite `D:/ojas_ims_preview_p013a.sqlite3` on `127.0.0.1:8774`. Viewports: 320, 375, 390, 768, 1024, 1440, 1920 including list, Start New Batch, Edit Batch, faculty load, validation 400, dashboard Ongoing Batches KPI, admissions placeholder. Screenshots: `docs/verification/p013/`. P012A remained a separate commit (`ef66115`).

## Git and local files

Branch `feature_1` tracking `origin/feature_1`. P008A: `1df9399`. P009: `2b04fe6`. P010A: `147c5d3`. P011A: `5945df0`. P012A: `ef66115`. P013A: `0bc5339`. P014A checkpoint follows successful acceptance on this branch.
