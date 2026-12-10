# Security Review

OjasIMS-R1-P002 static review. No settings were changed. No secrets are copied here. `.env` is ignored by git (`.gitignore` line for `.env`). `git ls-files` shows `.env.example` only, and that file contains placeholders.

Findings are observations. Corrections were not implemented.

## Critical

None in the tracked tree. No password, token, or database URL was found in the files read for this review. This does not certify the Neon project or the Render service.

## High

| ID | Finding | Recommended action |
| --- | --- | --- |
| H1 | `build.sh` runs `python manage.py migrate --noinput`, and `render.yaml` sets `autoDeploy: true`. A deploy builds against whatever `DATABASE_URL` is stored on that Render service. The README says the build script does not migrate. The script is the one that runs. | Before the next production deploy, confirm the attached database is the intended one and that auto-migrate on every push is accepted. Do not point the preview service at a production branch by accident. |
| H2 | `python manage.py test` without `--settings=config.settings.test` uses `config.settings.local` and therefore `DATABASE_URL`. Django can open that host to create a test database. | Keep using `config.settings.test`, as P002 did. Do not run the bare `manage.py test` command against Neon. |

## Medium

| ID | Finding | Recommended action |
| --- | --- | --- |
| M1 | Dashboard and `/admissions/` use `@login_required` only. Enquiry pages check roles. Every role defined today may view enquiries, so the dashboard matches that rule only by coincidence. | When roles change, call a permission helper from the dashboard. Do not show mobile numbers to a role that cannot open the enquiry list. |
| M2 | Enquiry codes are allocated with `Max()` and no row lock or retry. Concurrent creates can fail the unique constraint or, in a race, need a manual retry the UI does not implement. | Replace the generator before go-live volume. Keep the unique constraint. |
| M3 | Mobile format is a Python validator, not a database constraint. `save()` does not call `full_clean()`. | Keep form entry on the form path. Add a constraint only with an approved migration. |
| M4 | Production sets secure cookies, SSL redirect, nosniff, and a referrer policy. It does not set `SECURE_HSTS_SECONDS` or a Content-Security-Policy. | Add HSTS after HTTPS is confirmed stable. CSP belongs with a decision to keep or vendor the CDN assets. |
| M5 | Bootstrap CSS, Bootstrap Icons, and Bootstrap JavaScript load from jsDelivr in `templates/layouts/base.html` without Subresource Integrity. | Vendor the files or pin them with SRI when the layout task touches that template. |
| M6 | Password-reset routes are included via `django.contrib.auth.urls`. Production does not set `EMAIL_BACKEND` or an SMTP host. Local settings use the console backend. | Leave reset disabled in the UI until email is configured. A broken reset should not be linked from login. |
| M7 | `role_required` adds a message and then raises `PermissionDenied`. There is no custom 403 template, so the message is easy to miss. Access is still denied. | A 403 page can be added with the layout work. Do not turn the denial into a silent redirect that skips the status code. |
| M8 | `MEDIA_ROOT` is local disk. Render’s free disk is ephemeral. **P018-B2** stores expense attachments privately on local filesystem in dev/test (`ExpenseAttachment.file`); **durable object storage remains a production blocker** (C55 D-P018-20). No malware scanning on uploads. | Do not treat local attachment storage as production-ready; student documents still unaddressed. |
| M9 | The course seed migration’s reverse function deletes those course names. | Do not reverse `courses.0002` on a database that has enquiries. |

## Low

| ID | Finding | Recommended action |
| --- | --- | --- |
| L1 | Login is not rate-limited. Acceptable for a small staff group. Revisit before a public URL is advertised. | No change in the layout task. |
| L2 | `django-debug-toolbar` is pinned for local installs and is not in `INSTALLED_APPS`. | Leave it disabled in production. |
| L3 | Sessions use Django defaults (database sessions, about two weeks, HttpOnly, SameSite Lax). Production marks the session cookie secure. | Enough for the current staff app. |
| L4 | Django groups exist on the user model and are unused. Authorization is the `role` field. | Do not invent a second permission system until B15 is approved. |
| L5 | `docs/reference/frontend_v2/js/data.js` holds fictional demo people, mobiles, and `example.com` mail. `storage.js` tells the reader not to enter real student data. The prototype is not wired into Django static files. | Keep the prototype under `docs/`. Do not collect it into `STATIC_ROOT` or paste real records into it. |
| L6 | Local `DEBUG` is forced on in `config/settings/local.py`. Production forces it off. Test settings force it off. | Do not copy local settings into production. |

## Authentication and sessions (facts)

- Login, logout, password change, and password reset views come from Django.
- Logout is a POST with a CSRF token in `templates/includes/topbar.html`.
- `CsrfViewMiddleware` is enabled.
- Production `CSRF_TRUSTED_ORIGINS` comes from the environment. `render.yaml` sets `https://ojas-ims.onrender.com`.
- `ALLOWED_HOSTS` is empty unless `DJANGO_ALLOWED_HOSTS` is set. Local settings override that to localhost. The blueprint sets `ojas-ims.onrender.com`.
- Superusers are treated as Admin by `get_user_role`. They still pass through the same enquiry checks as Admin. P015-B3 fee-change approval treats superuser as Admin (can approve); Counsellor remains the only requester role.

## Role coverage versus the names in this review

| Name in the review request | In `accounts.User.Role` |
| --- | --- |
| Director | `DIRECTOR` |
| Manager | `MANAGER` |
| Admin | `ADMIN` (label Administrator) |
| Counsellor | `COUNSELLOR` |
| Receptionist | `RECEPTIONIST` |
| Accountant | Not present. Closest label is Finance. |
| Lab Coordinator | Not present. Closest label is Coordinator. |
| Faculty | Not present |

Enquiry view is allowed for every current role. Enquiry create and edit exclude Finance. Converted and Closed require Admin, Manager, or Director. A full matrix for future modules is decision B15. This task did not add roles.

### P015-B3 fee-change matrix (C29)

| Action | Counsellor | Admin | Director | Manager | Finance |
| --- | --- | --- | --- | --- | --- |
| Submit fee-change request | Yes | No | No | No | No |
| View own request history | Yes | — | — | — | — |
| Approval workspace (all requests) | No | Yes | Yes | No | No |
| Approve / reject | No | Yes | Yes | No | No |
| Self-approve own request | N/A | Blocked | Blocked | — | — |

Server-side `@role_required` on every fee-change endpoint; CSRF on approve/reject POST. Direct agreed-fee POST after payment history remains blocked on admission edit and Django admin readonly. Remaining limitation: privileged raw SQL / `QuerySet.update` can still rewrite financial rows (same class as B19).

### P015-B4 payment reversal matrix (C30)

| Action | Director | Admin | Manager | Finance | Counsellor |
| --- | --- | --- | --- | --- | --- |
| Reverse POSTED payment | Yes | No | No | No | No |
| View reversal history (with payment view) | Yes | Yes | Yes | Yes | Yes |
| Restore REVERSED → POSTED | No | No | No | No | No |

`reverse_payment` enforces Director role and CSRF-protected POST UI. Original payment facts and completed reversal metadata are frozen in `Payment.save`; admin remains add/delete disabled and readonly. Locking uses `select_for_update(of=("self",))` on admission → payment → associated receipt (P016-B4) to avoid PostgreSQL `FOR UPDATE` on nullable outer joins. Receipt VOID shares the same actor/reason/timestamp. B19/P021 still applies to raw SQL / `QuerySet.update`. Always run pytest with `DJANGO_SETTINGS_MODULE=config.settings.test` so a shell `config.settings.local` override cannot point automated tests at Neon.

### P016-B1 / B2A / B3 / B4 receipt security

- Server-only MOT allocation via `create_official_receipt` from authorized `record_payment` only (no client MOT fields).
- Cutover flags env-only; users cannot toggle via forms; request parameters cannot enable live issuance.
- Live activation requires external register + void readiness; synthetic path is test/local only.
- P016-B4: `void_official_receipt` is internal only (`authorized_reversal_context`); no public VOID endpoint; temporary ISSUED reverse guard removed.
- `Receipt` / `ReceiptSequence` admin: no add/delete; fields readonly.
- Application `save()` freezes number, payment link, snapshots; ordinary saves cannot VOID; controlled `_allow_official_void_transition` only; VOID terminal.
- Inconsistent POSTED+VOID (or unexpected receipt status) blocks reversal; no silent repair.
- View: `can_view_receipts` (= payment view roles). Print/PDF: `can_print_receipts` (Director/Admin/Finance) — does **not** grant reverse authority.
- PDF / receipt HTML / print / expense attachment downloads use `Cache-Control: private, no-store` via `confidential_delivery` (P021-B5); PDFs generated in memory; no public media storage; VOID filename `MOT…-VOID.pdf`.
- Rendering does not mutate Receipt/Payment/sequence. Access events logged lightly; reverse/void structured logs (audit app still empty).
- B19/P021: raw SQL / `QuerySet.update` can still mutate rows.
- External MOT collision not verified from app data alone — production cutover gate.
- Do not enable live issuance in production before external register clearance + ENABLED; `RECEIPT_VOID_INTEGRATION_READY` default True after B4A does **not** alone enable live MOT.
- FreeSans fonts: GNU FreeFont 20120503 with in-repo GPL COPYING (`static/fonts/pdf/`).
- P016-B3A presentation checkpoint **`3148db6`**; P016-B4/B4A VOID+reverse accepted on `feature_1` @ **`bb39a73`** (not pushed).
- **P017-A / C34:** Fee dues/follow-up architecture decisions approved. **P017-B1:** `can_view_fee_dues` (payment-view / admission-view roles) gates `/finance/fee-dues/` and sidebar visibility; Collect Payment remains Admin/Director/Finance only — Manager/Counsellor may view dues but cannot collect. **P017-B2.1A / C35 + P017-B2.2A / C36:** Schedule configure roles Director/Admin/Counsellor. Configure/detail/history/activate URLs wired; activate always rejected server-side (`schedule_activation_is_ready` fail-closed; accepted under B2.2A). Admin remains read-only. Collect/reverse/fee-dues/fee-change/receipt print helpers unchanged. Manager/Finance cannot configure. **P017-B2.3 / B2.3A / C37:** Allocation is internal service-only (no manual endpoints; no new roles). Cross-admission baseline/allocation rejected server-side. Django admin read-only for `FeeScheduleBaselinePayment` / `PaymentAllocation`. **P017-B2.4 / C38:** Review resolution Director/Admin only (`can_resolve_fee_schedule_review`); Counsellor keeps draft configure but cannot prepare review replacements. Review-event admin read-only. **P017-B2.5 / B2.5A / C39 + P017-B2A / C40:** Installment due/overdue/aging are dynamic; Fee Dues viewing scope unchanged; activation still fail-closed. **P017-B3.1 / B3.1A / C41 ACCEPTED:** Fee follow-up permission helpers only (no routes); admin read-only for follow-up models; B19/P021 raw SQL / `QuerySet.update` bypass limitations remain. **P017-B3.2 / B3.2A ACCEPTED / C42:** Follow-up create/detail/update/reassign routes gated by `can_create_fee_followup`, `can_view_fee_followups`, `can_update_assigned_fee_followup`, `can_assign_fee_followup`; CSRF on POST; stale assignment/change-event ids on mutating forms; collect/reverse permissions unchanged; activation/MOT still blocked. **P017-B3.3 / B3.3A / C43 + P017-B3.4 / B3.4A / C44:** Interaction/promise/closure/reopen mutations use existing follow-up permission helpers (`can_record_fee_followup_interaction`, `can_request_fee_followup_closure`, `can_decide_fee_followup_closure`, `can_manage_fee_followup_reopen_review`); self-approval/self-rejection blocked; POST+CSRF; stale freshness tokens; durable lifecycle evidence on domain rows (audit helper remains log-only); admin read-only; B19/P021 raw SQL / `QuerySet.update` bypass remains. **P017-B3.5 / C45 + P017-B3A / C46:** Unified Fee Dues workspace remains GET-only for list/tab rendering; follow-up tabs require `can_view_fee_followups` (unauthorized tabs redirect); My Follow-ups uses authenticated user identity only; summary cards and filters apply authorized scope before search/pagination; mutations continue through existing detail/action routes and services. Consolidated B3A acceptance recorded. **P017-B4 / C47 + P017-B4A / C48:** Dashboard Fee Dues overview is GET-only; financial metrics require `can_view_fee_dues`; follow-up Action Centre / Dues Follow-ups KPI require `can_view_fee_followups` (unauthorized sections omitted — not fabricated zeros); deep links reuse Fee Dues routes without expanding roles. B4A portfolio optimization preserved annotated/scoped aggregation (no cross-user cache). Specs: `docs/FEE_DUES_FOLLOWUP_SPECIFICATION.md`, `docs/FEE_FOLLOWUP_MANAGEMENT_SPECIFICATION.md`, `docs/DASHBOARD_SPECIFICATION.md`.
- **P018-A / C49:** Expense Management architecture (EX01–EX22).
- **P018-B1 / B1A ACCEPTED (C50–C51):** Expense Category Master — `can_view_expense_categories` / `can_manage_expense_categories` (Director/Admin manage; Manager/Finance view; Counsellor denied). Mutations via services; Django admin read-only (no add/delete). CSRF + POST for lifecycle. No hard delete. Categories remain organization-wide.
- **P018-B2 / B2A ACCEPTED (C56):** Expense draft/create/submit + attachments (`finance.0015`). Creation helpers + centre scope; private attachment download; type/size validation only (**no malware scan**).
- **P018-B3 / B3A ACCEPTED (C58):** Expense approval (`finance.0016`). Approve/reject/withdraw/reopen/cancel enforced server-side with centre scope + **C57 self-decision block** (creator/submitter/incurred_by). Append-only `ExpenseApprovalHistory`. Matrix **160/160** (B3 baseline).
- **P018-B4 / B4A ACCEPTED (C60):** Expense payments (`finance.0017`). Record payment: Director/Admin/`FINANCE` with centre scope; overpay blocked under row lock. **Director-only** full reverse with mandatory reason (C59/D-P018-23). Non-cash `transaction_reference` required (D-P018-22). `cancel_approved_expense` blocked when POSTED payments exist (D-P018-18). Separate from student `Payment`/MOT. Matrix **200/200**. Durable object storage still required for production attachments.
- **P018-B5 / B5A ACCEPTED (C62):** Recurring expenses (`finance.0018`). View/create/generate: Director/Admin/Manager/`FINANCE` with centre scope. Config/pause/resume/skip: Director/Admin only. POST-only mutations; GET never allocates REC or generates expenses. Occurrence uniqueness + service idempotency. Generated expenses remain subject to existing approval/payment permissions. Matrix **287/287**.
- **P018-B6 / B6A ACCEPTED (C64):** Expense reports + advanced register (read-only). Role permission **and** centre scope before filter/aggregate/paginate; unauthorized filter values rejected; GET never mutates financials; Manager visibility not expanded beyond existing expense view rules; Counsellor denied; drill-downs preserve centre/date filters. Matrix **230/230**. No new report-only roles.
- **P018-B7 / B7A ACCEPTED (C66):** Dashboard expense overview gated by `can_view_expenses`; unauthorized roles omit the section (not ₹0); centre-scoped aggregates; GET immutable; no new roles. Matrix **220/220**.
- **P018-BA ACCEPTED (C67):** Consolidated security verification across Centre/expense/approval/payment/recurring/report/dashboard endpoints. Durable object storage and P021 immutability remain production/documentation limitations.
- **P018-CF / C53–C54:** Centre Foundation implemented — Dir/Admin org-wide centre manage; membership-scoped access helpers; session selection revalidated server-side; admin read-only; branding Anantapuramu remains non-authoritative; unscoped modules unchanged.
- **P019 COMPLETE for R1 development (C68–C81):** Faculty Compensation through reports, dashboard strip, and BA consolidated acceptance — configuration/entitlements/payouts Centre-scoped; reports + dashboard via `can_view_faculty_compensation_reports` (Dir/Admin/Manager/`FINANCE`); Counsellor section omitted (not ₹0); batch contribution gated on student payment view permission; dashboard GET immutable; EX20 preserved. Development accepted; production not authorized. BA evidence: `docs/verification/p019-ba/`. Matrix: `docs/FACULTY_COMPENSATION_SECURITY_PERMISSION_MATRIX.md`.
- **P020-A ACCEPTED (C82–C83):** Unified financial reporting architecture — `docs/UNIFIED_FINANCE_SECURITY_PERMISSION_MATRIX.md`.
- **P020-B1/B1A ACCEPTED (C84–C85):** foundation auth-before-aggregation; FI17; EX20; read-only.
- **P020-B2/B2A ACCEPTED (C86–C87):** activity metrics reuse B1 contracts; combined UF-OUT-VALID/UF-DIFF-CO fail closed on incompatible/restricted components (no partial sums); no new roles/views/URLs; read-only. P021 still required.
- **P020-B3/B3A ACCEPTED (C88–C89):** current balance metrics reuse B1 auth/date/envelopes; UF-PAY-TOTAL fail closed when faculty/expense restricted; FI17 student legacy unscoped; EX20; read-only; no new roles/views/URLs. P021 still required.
- **P020-B4/B4A ACCEPTED (C90–C91):** Centre-wise reporting; unauthorized Centre fail-closed; membership revocation re-evaluated per request; Centre-sliced student unavailable; no new roles/views/URLs. P021 still required.
- **P020-B5/B5A ACCEPTED (C92–C93):** Dashboard GET presentation only; independent domain permissions; unauthorized Centre fail-closed; restricted faculty amounts omitted; no permission expansion; no financial mutations on GET. P021 still required.
- **P020-B6/B6A ACCEPTED (C94–C95):** Finance Reports workspace; OR of existing domain permissions only; unauthorized Centre fail-closed; domain tabs preserve EX20; read-only GET; no exports; no permission expansion. P021 still required.
- **P020-BA ACCEPTED (C96):** Consolidated security/isolation/revocation/leakage checks under development acceptance; no permission expansion; production deployment NOT AUTHORIZED. Readiness handoff: `docs/P021_SECURITY_REVIEW_READINESS.md`.
- **P021-A ACCEPTED (C97–C98):** Security architecture, STRIDE threat model, attack surface, role matrix, findings register, remediation roadmap. Evidence: `docs/verification/p021-a/`.
- **P021-B1/B1A ACCEPTED (C99–C100):** Authentication / password / session remediation. F-AUTH-01 and F-SESS-01 remediated. Evidence: `docs/verification/p021-b1/`.
- **P021-B2/B2A ACCEPTED (C101–C102):** RBAC / object authorization. F-AUTHZ-01 and F-ADM-01 remediated; F-OBJ-01 partially remediated (expense routes). Evidence: `docs/verification/p021-b2/`.
- **P021-B3/B3A ACCEPTED (C103–C104):** Centre isolation and reporting security. F-AUTHZ-02 and F-OBJ-01 Centre remainder remediated; FI17 preserved. Evidence: `docs/verification/p021-b3/`.
- **P021-B4/B4A ACCEPTED for development gates (C105–C106):** financial integrity. F-FIN-02 remediated; F-FIN-01 partially remediated; F-PG-01 OPEN (no isolated PostgreSQL). Evidence: `docs/verification/p021-b4/`.
- **P021-B5/B5A ACCEPTED for development gates (C107–C108):** private files + receipt delivery. F-FILE-02 remediated; F-FILE-01 application-level remediated; durable production storage PENDING; F-PG-01 OPEN; F-FIN-01 residual preserved. Evidence: `docs/verification/p021-b5/`.
- **P021-B6/B6A ACCEPTED for development gates (C109–C110):** HSTS + LOGGING + headers/health/errors. F-HDR-02 app remediated (deploy PENDING); F-LOG-01 app remediated (shipping PENDING); F-HDR-01 CSP-RO partial; F-PG-01 OPEN; F-FILE-01 prod PENDING. Evidence: `docs/verification/p021-b6/`.
- **P021-BA ACCEPTED (C111):** consolidated security acceptance + traceability. Evidence: `docs/verification/p021-ba/` + `docs/P021_FINAL_SECURITY_ACCEPTANCE_REPORT.md`. **P021 COMPLETE** (application-level). Infra blockers remain OPEN. **Production NOT AUTHORIZED.** Ready for P022 isolated UAT entry.

## Frontend reference

The prototype has no authentication. Its README states that data stays in one browser and must not include real student or financial records. The bundled rows look like demonstrations. No secret key or connection string was found in `docs/reference/frontend_v2/`.
