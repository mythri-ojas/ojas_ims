# Development Roadmap

Release 1 proceeds one approved feature at a time. A row in this list is a sequence, not permission to build it. Business rules marked pending in `DECISION_LOG.md` block the feature that depends on them.

## Sequence

| # | Feature | Depends on | Notes |
| --- | --- | --- | --- |
| 1 | Project foundation and architecture | — | P001 wrote rules and docs. P002 verified them, reviewed boundaries, and passed the isolated test suite. No feature code was added. |
| 2 | Responsive application layout | 1 | Shell, offcanvas, breadcrumbs, page header. No new business modules. |
| 3 | Branding and logo | 2 | Tokens, type, existing logo file. Text fallback. |
| 4 | Authentication and login experience | 2, 3 | Restyle login. Keep Django auth. No new user model. |
| 5 | Enquiry management | 4 | Backend exists. UI alignment and any field changes need approval. |
| 6 | Enquiry follow-up | 5 | History model exists. Keep it server-side. |
| 7 | Course master | 4 | Model exists. Staff UI and whether a fee belongs on the course are undecided. |
| 8 | Faculty master | 7 | No model. P002 recommends a future `faculty` app, still waiting on approval. Do not create it inside the layout task. |
| 9 | Batch creation and management | 7, 8 | Empty app. Number format is not approved. |
| 10 | Student registration | 7 | P002 recommends keeping students inside `admissions` unless a shared person record is approved. |
| 11 | Direct admission | 9, 10 | Empty admissions app. |
| 12 | Enquiry-to-admission conversion | 6, 11 | Today, Converted is only an enquiry status. |
| 13 | Initial fee collection | 11 | Done in P015-B1/B2 (C26/C27). |
| 14 | Admission listing and details | 11 | Done in P014 (+ finance panels in P015). |
| 15 | Outstanding dues | 13 | **P017 COMPLETE for R1** (C33–C48): Fee Dues workspace + dashboard. Activation/MOT still gated. |
| 16 | Subsequent payments | 13, 15 | Collect Payment + reversal (C26/C30). |
| 17 | Receipt generation and printing | 13 | **P016 COMPLETE (B1–B4A)** @ `bb39a73`. Live MOT still gated. |
| 18 | Fee modification approval | 13 | Done in P015-B3 / C29. |
| 19 | Institute expenses | 4 | **P018-BA COMPLETE (C67)** — development accepted. Production not authorized. Next: **P019-B1** (after P019-A / C68). |
| 20 | Faculty salary and revenue sharing | 8, 9, 19 | **P019 COMPLETE for R1 development (C69–C81)** — config→payouts→reports→dashboard→BA (`finance.0019–0022`). |
| 21 | Unified financial integration | 15–20 | **P020-A…B6/B6A ACCEPTED (C82–C95)** — foundation through consolidated reports + exact drill-downs. **Next: P020-BA** after separate authorization. |
| 21 | Revenue dashboard | 13, 19, 20 | Prototype screen exists. Do not label a partial figure as profit. |
| 22 | Operations dashboard | 5, 9, 14 | Current dashboard is a partial enquiry view. |
| 23 | User management and permissions | 4 | Admin can edit users. No in-app user UI. |
| 24 | Audit logging | 5 onward | Empty app. Add when a feature has a defined audit event. |
| 25 | Automated testing | Each feature | Required in the same change as the feature. |
| 26 | Responsive and accessibility testing | 2 onward | Manual viewports listed in `DESIGN_SYSTEM.md`. |
| 27 | Production deployment | Prior features accepted | Do not deploy from a feature task. |

Certificates are an installed empty app. Implement them only after a separate approval that names the certificate fields and who may issue them.

## Suggested next task

**P017-B2.4 / B2.4A Reconciliation — ACCEPTED.** Spec: `docs/FEE_DUES_FOLLOWUP_SPECIFICATION.md` (C38 / RC01–RC16). Migration `0008`, `fee_reconciliation.py`, reverse/fee-change integration, review workspace; AY seven-width evidence in `docs/verification/p017-b2-4/`.

**P017-B2.5 / B2.5A installment due/overdue — ACCEPTED** (C39; `docs/verification/p017-b2-5/`).

**P017-B2A final installment acceptance — ACCEPTED (local).** Evidence: `docs/verification/p017-b2a/`. Operational ACTIVE remains fail-closed.

**P017-B3.1 / B3.1A fee follow-up DB foundation — ACCEPTED.** Migration `0010`; models + constraints + permission helpers; evidence `docs/verification/p017-b3-1/`.

**P017-B3.2 / B3.2A fee follow-up operations — ACCEPTED.** Migration `0011`; create/reassign/update services + limited UI routes; evidence `docs/verification/p017-b3-2/`.

**P017-B3.3 / B3.3A interactions & promises — ACCEPTED.** Migration `0012`; evidence `docs/verification/p017-b3-3/`.

**P017-B3.4 / B3.4A closure & reopen — ACCEPTED (local).** Migration `0013` (CL01–CL23 / SR01–SR04 / TC01–TC07 / C44); evidence `docs/verification/p017-b3-4/`.

**P017-B3.5 / B3A — ACCEPTED (local).** Unified Fee Dues workspace (**WS01–WS12** / C45) + consolidated follow-up acceptance (**C46**); evidence `docs/verification/p017-b3-5/` and `docs/verification/p017-b3a/`. No migration beyond `0013`. Fee Follow-up Management submodule complete for R1 development.

**P017 — COMPLETE for Release 1 development (C33–C48).** Outstanding, installments, follow-ups, unified workspace, and dashboard integration accepted. Evidence through `docs/verification/p017-b4a/`. Live MOT remains gated. PostgreSQL concurrency remains a release blocker. **Not production-ready.**

**P018-A — Expense Management architecture COMPLETE (docs only / C49 EX01–EX22).** Evidence: `docs/verification/p018-a/`.

**P018-B1 / B1A — Expense Category Master ACCEPTED (C50–C51).** `ExpenseCategory` + `finance.0014`; suite **727**; evidence `docs/verification/p018-b1/` and `docs/verification/p018-b1a/`.

**P018-CF — Centre Foundation COMPLETE (C52–C54).** `apps.core` Centre + UserCentreMembership; scope helpers; selection; suite **748**; evidence `docs/verification/p018-cf-ba/`.

**P018-B2 / B2A — Expense draft/create/submit + attachments ACCEPTED (C55–C56).** `finance.0015`; evidence `docs/verification/p018-b2a/`.

**P018-B3 / B3A — Expense approval ACCEPTED (C57–C58).** `finance.0016_expense_approval_foundation`; evidence `docs/verification/p018-b3a/`.

**P018-B4 / B4A — Expense payments ACCEPTED (C59–C60).** Evidence `docs/verification/p018-b4a/`.

**P018-B5 / B5A — Recurring expenses ACCEPTED (C61–C62).** `finance.0018_recurring_expense_foundation`; REC numbering; manual generation; skip/pause/resume; suite **835**; browser **98/0**; matrix **287/287**; evidence `docs/verification/p018-b5a/`. Advances/refunds/recovery deferred. Durable object storage remains production blocker.

**P018-B6 / B6A — Register/reports ACCEPTED (C63–C64).** Read-only aggregates; Reports workspace; advanced register filters; suite **845**; browser **112/0**; matrix **230/230**; evidence `docs/verification/p018-b6a/`. No new migration. Exports deferred.

**P018-B7 / B7A — Dashboard expense integration ACCEPTED (C65–C66).** `expense_dashboard.py` on Operations Dashboard; Fee Dues preserved; matrix **220/220**; browser **112/0**; evidence `docs/verification/p018-b7a/`. No new migration.

**P018-BA — Consolidated acceptance COMPLETE (C67).** Matrix **325**; suite **862**; browser **196/0**; evidence `docs/verification/p018-ba/`. Development accepted; production not authorized.

**P019-A — Faculty Compensation architecture COMPLETE (C68 / FC01–FC22).** Specs + evidence `docs/verification/p019-a/`.

**P019-B1 / B1A — Compensation configuration ACCEPTED (C69–C70).** `FacultyCompensationAgreement` + FCA numbering (`finance.0019`); evidence `docs/verification/p019-b1/` + `p019-b1a/`.

**P019-B2 / B2A — Entitlement drafting ACCEPTED (C71–C72).** `finance.0020`; evidence `docs/verification/p019-b2/` + `p019-b2a/`.

**P019-B3 / B3A — Entitlement approval ACCEPTED (C73–C74).** `finance.0021`; evidence `docs/verification/p019-b3/` + `p019-b3a/`.

**P019-B4 / B4A — Payouts & reversals ACCEPTED (C75–C76).** `finance.0022`; evidence `docs/verification/p019-b4/` + `p019-b4a/`.

**P019-B5 / B5A — Register + financial reports ACCEPTED (C77–C78).** No new migration; evidence `docs/verification/p019-b5/` + `p019-b5a/`. Suite **916**; browser **112**.

**P019-B6 / B6A — Dashboard strip ACCEPTED (C79–C80).** `faculty_compensation_dashboard.py` on Operations Dashboard; matrix **150**; E2E A–O; browser **84/0/0**; ORM flat; evidence `docs/verification/p019-b6/` + `p019-b6a/`.

**P019-BA — Consolidated acceptance ACCEPTED (C81).** Matrix **310**; E2E A–Y; browser **196/0/0**; suite **929**; evidence `docs/verification/p019-ba/`. **P019 Faculty Compensation Management development accepted. Production NOT AUTHORIZED.**

**P020-A — Unified Financial Integration architecture ACCEPTED (C82–C83).** Evidence: `docs/verification/p020-a/`.

**P020-B1 / B1A — Reporting foundation ACCEPTED (C84–C85).** Evidence: `docs/verification/p020-b1/` + `p020-b1a/`.

**P020-B2 / B2A — Activity & reversals ACCEPTED (C86–C87).** `unified_financial_activity.py`; matrix **180**; E2E A–T; UF-OUT-VALID / UF-DIFF-CO; schema `finance.0022`. Evidence: `docs/verification/p020-b2/` + `p020-b2a/`.

**P020-B3 / B3A — Current receivables & payables ACCEPTED (C88–C89).** `unified_financial_balances.py`; matrix **200**; E2E A–Y; UF-PAY-TOTAL; UF-DIFF-RP deferred; schema `finance.0022`. Evidence: `docs/verification/p020-b3/` + `p020-b3a/`.

**P020-B4 / B4A — Centre-wise reporting ACCEPTED (C90–C91).** `unified_financial_centres.py`; matrix **180**; E2E A–Y; FI17 Centre-sliced student unavailable; schema `finance.0022`. Evidence: `docs/verification/p020-b4/` + `p020-b4a/`.

**P020-B5 / B5A — Executive dashboard + Financial Action Centre ACCEPTED (C92–C93).** `unified_financial_dashboard.py`; matrix **200**; browser **112**; schema `finance.0022`. Evidence: `docs/verification/p020-b5/` + `p020-b5a/`.

**P020-B6 / B6A — Consolidated reports + exact drill-downs ACCEPTED (C94–C95).** `unified_financial_reports.py` Finance Reports workspace; page size 20; totals before pagination; dashboard cards deep-link to exact populations; matrix **220**; E2E A–Y; browser **126**; schema `finance.0022`. Evidence: `docs/verification/p020-b6/` + `p020-b6a/`.

**P020-BA — Final consolidated acceptance ACCEPTED (C96).** Matrix **400**; E2E A–AH; browser **196**; schema `finance.0022`. Evidence: `docs/verification/p020-ba/` + `docs/P020_FINAL_ACCEPTANCE_REPORT.md`. **P020 COMPLETE** for R1 development. **P021 not started. Production NOT AUTHORIZED.**

**P021-A — Security architecture, threat model & baseline audit ACCEPTED (C97–C98).** Specs under `docs/P021_*.md`; evidence `docs/verification/p021-a/`.

**P021-B1/B1A — Authentication, password and session security ACCEPTED (C99–C100).** Evidence `docs/verification/p021-b1/`. Schema `accounts.0002`.

**P021-B2/B2A — Role/object authorization ACCEPTED (C101–C102).** Evidence `docs/verification/p021-b2/`.

**P021-B3/B3A — Centre isolation and reporting security ACCEPTED (C103–C104).** Evidence `docs/verification/p021-b3/`.

**P021-B4/B4A — Financial integrity ACCEPTED for development gates (C105–C106).** F-FIN-02 done; F-FIN-01 partial; F-PG-01 OPEN. Evidence `docs/verification/p021-b4/`.

**P021-B5/B5A — Private files / receipt delivery ACCEPTED for development gates (C107–C108).** F-FILE-02 done; F-FILE-01 app done / prod storage PENDING; F-PG-01 OPEN. Evidence `docs/verification/p021-b5/`.

**P021-B6/B6A — Application / production / operational security ACCEPTED for development gates (C109–C110).** F-HDR-02 app done / deploy PENDING; F-LOG-01 app done / shipping PENDING; F-PG-01 OPEN. Evidence `docs/verification/p021-b6/`.

**P021-BA — Consolidated security acceptance ACCEPTED (C111).** Evidence `docs/verification/p021-ba/` + final consolidated P021 docs. **P021 COMPLETE** (application-level). Production blockers remain OPEN. **P022 (next) — isolated UAT.** Production NOT AUTHORIZED.

**P022-A — UAT planning / traceability / isolated environment ACCEPTED (C112 / D-P022-01…04).** Evidence `docs/verification/p022-a/` + `docs/P022_*.md`. Suite **1101**. Business scenarios **NOT EXECUTED**. **Next: P022-B1** (institute operations UAT) after separate authorization. Production NOT AUTHORIZED.

**P022-B1/B1A — Institute operations UAT technical acceptance ACCEPTED (C113 / D-P022-05).** Evidence `docs/verification/p022-b1/` + `docs/P022_B1_*.md`. Suite **1110**. Browser **140**. Human sign-off pending. Production NOT AUTHORIZED.

**P022-B2/B2A — Student finance UAT technical acceptance ACCEPTED (C114 / D-P022-06).** Evidence `docs/verification/p022-b2/` + `docs/P022_B2_*.md`. B2 **165 PASS**; browser **147**; recon variance **0.00**. Human sign-off pending. Production NOT AUTHORIZED.

**P022-B3/B3A — Expense and faculty compensation UAT technical acceptance ACCEPTED (C115 / D-P022-07).** Evidence `docs/verification/p022-b3/` + `docs/P022_B3_*.md`. B3 **120 PASS**; browser **182**; recon variance **0.00**; EX20 preserved. Human sign-off pending. **Next: P022-B4** (unified financial reporting UAT) after separate authorization. Production NOT AUTHORIZED.

**P022-B4/B4A — Unified financial reporting and management UAT technical acceptance ACCEPTED (C116 / D-P022-08).** Evidence `docs/verification/p022-b4/` + `docs/P022_B4_*.md`. UFIN **50 TECHNICAL PASS**; representative browser **21**; recon variance **0.00**; EX20 and Centre scope compatibility preserved. Human sign-off pending. **Next: P022-B5** (usability, security, and operational UAT) after separate authorization. Production NOT AUTHORIZED.

**P022-B5/B5A — Usability, security and operational UAT technical acceptance ACCEPTED (C117 / D-P022-10).** Evidence `docs/verification/p022-b5/` + `docs/P022_B5_*.md`. AUTH **25** and UX **20** TECHNICAL PASS; representative browser **27**; B5-D01 corrected. Human sign-off pending. **Next: P022-BA** (consolidated UAT and business acceptance) after separate authorization. Production NOT AUTHORIZED.

**P022-BA — Consolidated UAT technical acceptance ACCEPTED (C118 / D-P022-11).** Evidence `docs/verification/p022-ba/` + `docs/P022_BA_*.md`. Catalogue **565 TECHNICAL PASS**; recon variance **0.00**; full regression collected **1133**, exit code **0**. Human business acceptance pending. **Next: P023** production preparation after separate authorization and remaining prerequisites. Production NOT AUTHORIZED.
