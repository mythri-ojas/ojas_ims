# P022 Business Requirements Traceability Matrix

**Phase:** P022-A planning + P022-B1/B1A + P022-B2/B2A + P022-B3/B3A technical overlays  
**P021-BA baseline:** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**P022-A acceptance:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**P022-B1 acceptance:** `0609c90e938d28862e5de53dd01283c08b598609`  
**P022-B2 baseline start:** `7b84165821354be80635f0371d463c0be314be3a`  
**Branch:** `feature_1`  
**Schema:** `finance.0023 / accounts.0002`  
**Regression:** P021-BA **1097** → P022-A **1101** → P022-B1 **1110** → P022-B2 recorded in acceptance evidence (development evidence — **not** business UAT acceptance)  
**Business UAT formal sign-off:** **PENDING** (not fabricated)  
**B1 technical execution:** **ACCEPTED (C113)** for AUTH/DASH/ENQ/COURSE/FAC/BATCH/ADM  
**B2 technical execution:** **ACCEPTED (C114)** for PAY/RCT/DUES/FUP  
**B3 technical execution:** **ACCEPTED (C115)** for EXP/REC/FCOMP  
**B4 technical execution:** **ACCEPTED (C116)** for UFIN unified financial reporting  
**B5 technical execution:** **ACCEPTED (C117)** for AUTH/UX and representative CENTRE/security/operational checks  
**BA technical consolidation:** **ACCEPTED (C118)**; catalogue **565 TECHNICAL PASS**; human business acceptance **PENDING REVIEW**
**Production:** **NOT AUTHORIZED**  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [B1 matrix](P022_B1_SCENARIO_EXECUTION_MATRIX.md) · [B2 matrix](P022_B2_SCENARIO_EXECUTION_MATRIX.md) · [SF01–SF50](P022_B2_STUDENT_FINANCE_UAT_REPORT.md)

---

## 1. Purpose

Consolidate Release 1 approved requirement families into a single UAT-facing traceability view. Rows are **requirement families** (contiguous ranges listed explicitly). Domain IDs are primary keys; `C##` appear as acceptance anchors inside Source / Evidence columns.

**Hard rule:** Automated regression PASS does **not** mark formal business UAT acceptance. The **UAT status** column below remains the **business** status unless explicitly annotated as technical-only. P022-BA records technical PASS with **PENDING HUMAN REVIEW** for consolidated in-scope families. Formal business acceptance remains pending.

---

## 2. ID namespace collisions (mandatory disambiguation)

| Collision | Namespace used in this matrix | Domain |
| --- | --- | --- |
| `FD-01…FD-11` vs `FD01…FD25` | Fee dues keep hyphen (`FD-*`); faculty dashboard written `FD01–FD25 (faculty dash ns)` | Fee dues vs faculty compensation dashboard |
| `FC01–FC22` vs `FC01–FC05` | `FC01–FC22 (faculty compensation ns)` vs `FC01–FC05 (fee follow-up ns)` | Faculty compensation vs fee follow-up create/assign |
| `SR01–SR04` vs `SR01–SR40` | `SR01–SR04 (fee-edit ns)` vs `SEC-SR01…SR40` | Fee-edit gates vs security architecture |
| Two `FI##` catalogues | `FI01–FI25 (integration catalogue C82)` vs `FI01–FI18 (P020 BA orchestration ns)` | Integration rules vs BA orchestration matrix |

---

## 3. Scope classification legend

| Value | Meaning |
| --- | --- |
| **IN SCOPE — ISOLATED UAT** | Executable on disposable `.uat/` without Neon/MOT cutover |
| **REQUIRES HUMAN BUSINESS VALIDATION** | Needs business executor judgment / sign-off beyond automation |
| **INFRASTRUCTURE VERIFICATION PENDING** | App behavior may be ready; prod/infra PB still open |
| **DEFERRED** | Explicit R1 exclusion — not a UAT defect |
| **NOT APPLICABLE** | Does not apply to UAT programme |
| **OUT OF RELEASE 1 SCOPE** | Not part of R1 product scope |

---

## 4. Traceability matrix

| Requirement ID | Source | Module | Business purpose | Approved rule (brief) | Authorized role | Implementation reference | Automated test reference | Acceptance evidence | Proposed UAT scenario IDs | Expected outcome | UAT status | Known limitations | Production dependencies | Scope classification |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C17 / M6 | DECISION_LOG; P021-B1 | Auth | Password-only login UI | No MFA / Remember Me / self-registration in R1 | All active roles | accounts login forms/templates | test_p021_b1_acceptance.py; test_p022_b1_operations_uat.py | p021-b1; C99–C100; p022-b1; IO01 | UAT-AUTH-001…010 | Login works; MFA not offered | TECHNICAL PASS — PENDING HUMAN REVIEW (B1/IO01) | MFA deferred (SR27) | — | IN SCOPE — ISOLATED UAT |
| C99–C100 auth policy | P021_B1_AUTH_SECURITY_SPECIFICATION | Auth | Throttle + session lifetimes | 5 fails/15m; idle 30m; absolute 12h; password min 15 | All users | LoginThrottle; session middleware | test_p021_b1_acceptance.py; B1 AUTH class coverage | p021-b1; p021-ba AUTH; p022-b1 | UAT-AUTH-011…025 | Throttle/session match policy | TECHNICAL PASS — PENDING HUMAN REVIEW (B1/IO01–IO02) | Legacy short passwords remain login-valid | PB-03/04 Secure cookies on prod | IN SCOPE — ISOLATED UAT |
| SEC-SR01…SR04 | P021_CONSOLIDATED_SECURITY… (SEC namespace) | Security / AuthZ | AuthN + AuthZ + deny-default + least privilege | Server helpers authoritative; UI hide ≠ authorization | Per common.permissions matrix | common.permissions; login_required | test_p021_b2_acceptance.py; B1 role negatives | p021-b2; C101–C102; p022-b1 IO29/IO31 | UAT-AUTH-*; UAT-CENTRE-*; UAT-UX-* | Unauthorized denied server-side | TECHNICAL PASS — PENDING HUMAN REVIEW | — | — | IN SCOPE — ISOLATED UAT |
| C18 + DB01–DB12 | DASHBOARD_SPECIFICATION; p017-b4 | Dashboard | Enquiry + fee-dues dashboard strips | Unavailable KPIs ≠ fabricated zero | can_access_operations_dashboard | apps/core/dashboard.py; fee dues dashboard helpers | apps/core/test_dashboard.py; p017-b4; test_p022_b1_operations_uat.py | C18; C47–C48; p022-b1 IO03–IO04 | UAT-DASH-001…010 | Enquiry/dues tiles match queries | TECHNICAL PASS — PENDING HUMAN REVIEW (B1 ops KPIs) | Partial historical unavailability | — | REQUIRES HUMAN BUSINESS VALIDATION |
| UD01–UD30 / DE01–DE25 / FD01–FD25 (faculty dash ns) | UNIFIED_FINANCE_DASHBOARD; EXPENSE_DASHBOARD; FACULTY_COMPENSATION_DASHBOARD | Dashboard | Unified / expense / faculty strips | Read-only assemblers; EX20 separation; UF-DIFF-RP not a completed amount | Director/Admin/Finance/Manager per matrix | unified_financial_dashboard.py; expense_dashboard.py; faculty_compensation_dashboard.py | p020-b5a; p018-b7a; p019-b6a; p022-b4 | C65–C66; C79–C80; C92–C93; C116 | UAT-DASH-011…020; UAT-UFIN-* | Tiles match envelopes | TECHNICAL PASS — PENDING HUMAN REVIEW | UF-DIFF-RP deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C19–C21 | ENQUIRY_MANAGEMENT_SPECIFICATION | Enquiry | Create/list/follow-up/status | Converted ≠ admission until admission created; B2 multi-course deferred | can_view/manage_enquiries | apps/enquiries/ | apps/enquiries/tests/; test_p022_b1_operations_uat.py | C19–C21; p022-b1 IO05–IO09 | UAT-ENQ-001…030 | Enquiry lifecycle matches rules | TECHNICAL PASS — PENDING HUMAN REVIEW (B1) | B2 preferred timings/multi-course deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C22 | COURSE_MASTER_SPECIFICATION | Course | Course master active/inactive | Inactive excluded from new enrolment paths; B3 duration/category open | can_manage_courses | apps/courses/ | courses tests; test_p022_b1_operations_uat.py | C22; p022-b1 IO10–IO12/IO27 | UAT-COURSE-001…015 | Active/inactive gates enforced | TECHNICAL PASS — PENDING HUMAN REVIEW (B1) | B3 open questions | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C23 | FACULTY_MASTER_SPECIFICATION | Faculty master | Faculty master CRUD (not payouts) | Master only; compensation under P019 | can_manage_faculty | faculty master app | faculty master tests; test_p022_b1_operations_uat.py | C23; p022-b1 IO13–IO14/IO27 | UAT-FAC-001…020 | Master CRUD/active flags work | TECHNICAL PASS — PENDING HUMAN REVIEW (B1) | Faculty code deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C24 | BATCH_MANAGEMENT_SPECIFICATION | Batch | Batch lifecycle + capacity | Capacity/status gates; B17 scheduling conflicts open | can_manage_batches | apps/batches/ | batch tests; test_p022_b1_operations_uat.py | C24; p022-b1 IO15–IO19 | UAT-BATCH-001…025 | Capacity/status gates hold | TECHNICAL PASS — PENDING HUMAN REVIEW (B1) | B17 open | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C25 | ADMISSION_MANAGEMENT_SPECIFICATION | Admission | Enrolment + agreed fee + capacity | Agreed fee server-side; capacity enforced | can_manage_admissions | apps/admissions/ | admission tests; test_p022_b1_operations_uat.py | C25; p022-b1 IO20–IO28 | UAT-ADM-001…030 | Admission + fee agreement correct | TECHNICAL PASS — PENDING HUMAN REVIEW (B1; ADM authorized in B1) | Deep payment/receipt/fee-change remain B2 | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C26–C30 / P015-* | FINANCE_PAYMENT_SPECIFICATION | Payments | Record / reverse / fee-change gates | Decimal money; approved reverse; refunds/partial-reverse deferred | can_collect_payments; can_reverse_payments; fee-change helpers | finance payment services | payment tests; test_p022_b2_student_finance_uat.py | C26–C30; C114; SF02–SF21 | UAT-PAY-001…040 | Payments/reversals audit-consistent | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | Refunds deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| C31–C32 / P016-* | PAYMENT_RECEIPT_SPECIFICATION | Receipts | Synthetic receipt issue/void/reprint | Operational MOT blocked; GST invoice B11 out | can_print/view_receipts | receipt services + gates | receipt suites; test_p022_b2_student_finance_uat.py | C31–C32; C114; SF22–SF30 | UAT-RCT-001…025 | Synthetic OK; live MOT denied | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | Live MOT / external register | PB-08 | IN SCOPE — ISOLATED UAT |
| FD-01…FD-11 (fee dues ns) | FEE_DUES_FOLLOWUP_SPECIFICATION | Fee dues | Manual dues, schedules, follow-up roles, auto-close at zero | FD-08 manual only (no SMS/WhatsApp) | can_view_fee_dues; schedule helpers | fee_dues.py; fee_schedules.py | test_fee_dues.py; p017; B2 suite | C33–C34; C114; SF31–SF39 | UAT-DUES-001…020 | Dues/schedules match outstanding | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | Messaging deferred | RC16/OD22 fail-closed | IN SCOPE — ISOLATED UAT |
| RC01–RC16 | FEE_DUES_* / p017-b2-4 | Fee schedules | Reconciliation / review / activation readiness | RC16 activation fail-closed until authorized | Director/Admin resolve | fee_reconciliation.py | p017-b2-4; B2 suite | C38; SF31/SF35 | UAT-DUES-021…035 | Review OK; ACTIVE activation blocked | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | Operational activation not granted | Activation authorization | IN SCOPE — ISOLATED UAT |
| OD01–OD22 | FEE_DUES_* / p017-b2-5 | Fee dues | Due / overdue / aging classification | Confirmed totals exclude review-required; OD22 activation blocked | fee dues viewers | fee_installments.py | installment suites; B2 suite | C39; SF37–SF39 | UAT-DUES-036…055 | Aging buckets correct; activation blocked expected | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | — | — | REQUIRES HUMAN BUSINESS VALIDATION |
| FU01–FU12 | FEE_FOLLOWUP_MANAGEMENT_SPECIFICATION | Fee follow-up | Foundation models, one OPEN, FUP sequence | One OPEN follow-up rules | can_view/create fee followups | fee_followups.py | p017-b3-1; B2 suite | C41; SF40 | UAT-FUP-001…010 | Foundation rules hold | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | — | — | REQUIRES HUMAN BUSINESS VALIDATION |
| FC01–FC05 (fee follow-up ns) | p017-b3a; B3.2 | Fee follow-up | Create / assign / reassign / metadata | Assignment history durable | can_create/assign/update fee followup | create/reassign/update fee followup services | p017-b3-2; B2 suite | C42; SF40 | UAT-FUP-011…020 | Create/assign/reassign audited | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | Not faculty FC* | — | REQUIRES HUMAN BUSINESS VALIDATION |
| FP01–FP12 | FEE_FOLLOWUP_MANAGEMENT_SPECIFICATION | Fee follow-up | Promises / baselines / fulfillment | No stored missed flag; dynamic evaluation | can_record_fee_followup_interaction | fee_followup_interactions.py | p017-b3-3; B2 suite | C43; SF41–SF42 | UAT-FUP-021…030 | Promises fulfill/miss correctly | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | — | — | REQUIRES HUMAN BUSINESS VALIDATION |
| CL01–CL23 | FEE_FOLLOWUP_*; C44 | Fee follow-up | Closure / settlement / reopen | Durable PAY:/PAY_REV:/FEE_CHG:/FEE_INC: identities; CL22 legacy snapshots | decide / reopen manage helpers | fee_followup_lifecycle.py | test_fee_followup_lifecycle*.py; B2 suite | C44–C46; SF43–SF45 | UAT-FUP-031…045 | Closure/reopen/settlement chain correct | TECHNICAL PASS — PENDING HUMAN REVIEW (B2) | CL22 legacy limitation | — | REQUIRES HUMAN BUSINESS VALIDATION |
| SR01–SR04 (fee-edit ns) | p017-b3-4 / C44 | Fee change | Fee-edit / FCR gates under admission lock | Direct fee gates under admission lock | can_request/approve_fee_change | fee change services | lifecycle TC + SR tests; p022-b2 | C44; C114 | UAT-PAY-*; UAT-FUP-* | Unauthorized fee edits blocked | TECHNICAL PASS — PENDING HUMAN REVIEW | Not SEC-SR* | — | IN SCOPE — ISOLATED UAT |
| TC01–TC07 / WS01–WS12 / DB01–DB12 | p017-b3-4 / b3-5 / b4 | Fee workspace | Constraints + unified workspace + dues strip | WS11 export deferred | fee dues + FU view | fee_dues_workspace.py | B3.4/B3.5/B4 suites; p022-b2 | C45–C48; C114 | UAT-DUES-*; UAT-FUP-*; UAT-DASH-* | Workspace metrics match helpers | TECHNICAL PASS — PENDING HUMAN REVIEW | WS11 export deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| ARC01–ARC50 / D-CF-01…32 / C52–C54 | CENTRE_FOUNDATION_SPECIFICATION | Centre | Membership, revoke, isolation | Revocation next request; unscoped legacy student modules unchanged | Director/Admin assign; members scoped | centre membership services | test_p021_b3_acceptance.py; p022-b5; p022-ba | C52–C54; C103–C104; C117; C118 | UAT-CENTRE-001…030 | Isolation + revoke hold | TECHNICAL PASS — PENDING HUMAN REVIEW | Student Centre backfill deferred (FI17) | — | IN SCOPE — ISOLATED UAT |
| EX01–EX22 | EXPENSE_MANAGEMENT_SPECIFICATION; EXPENSE_MANAGEMENT_TRACEABILITY_MATRIX | Expenses | Expense domain lifecycle | EX20 faculty excluded; EX22 exports deferred; D-P018-13 amendments deferred; D-P018-17 advances deferred | expense helpers matrix | expense services/models | test_expenses_b*; p018-ba; test_p022_b3_expense_faculty_uat.py | C49–C67; C115; EF01–EF34 | UAT-EXP-001…050 | Draft→approve→pay→reverse correct | TECHNICAL PASS — PENDING HUMAN REVIEW (B3) | Amendments/advances/exports deferred | PB-02 storage | REQUIRES HUMAN BUSINESS VALIDATION |
| RE01–RE25 | RECURRING_EXPENSE_SPECIFICATION | Recurring | Recurring templates generate occurrences | Generate only; no auto-pay; RE22 no scheduler; RE25 export deferred | expense/recurring helpers | recurring expense services | test_expenses_b5*; test_p022_b3_expense_faculty_uat.py | C61–C62; C115; EF28–EF34 | UAT-REC-001…025 | Generate creates drafts; no auto-pay | TECHNICAL PASS — PENDING HUMAN REVIEW (B3) | No Celery scheduler | — | REQUIRES HUMAN BUSINESS VALIDATION |
| ER01–ER30 / DE01–DE25 | EXPENSE_REPORTING; EXPENSE_DASHBOARD | Expenses reporting | Expense reports + dashboard overview | ER17 historical as-of deferred; no exports | reporting roles | expense_reports.py; expense_dashboard.py | p018-b6a / b7a; test_p022_b3_expense_faculty_uat.py | C63–C66; C115; EF45–EF46 | UAT-EXP-*; UAT-DASH-* | Reports match services | TECHNICAL PASS — PENDING HUMAN REVIEW (B3 expense reports/dashboard) | ER17 deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| FC01–FC22 (faculty compensation ns) | FACULTY_COMPENSATION_SPECIFICATION | Faculty compensation | Agreements / entitlements / payouts / reverse | Separate from Expense (EX20); entitlement ≠ payout until posted; FC20 exports deferred; D-P019-08 proofs deferred | FC helpers (Director/Admin/Manager/Finance) | faculty compensation services | test_faculty_compensation_*; test_p022_b3_expense_faculty_uat.py | C68–C81; C115; EF35–EF44 | UAT-FCOMP-001…045 | Entitlement→payout→reverse audited | TECHNICAL PASS — PENDING HUMAN REVIEW (B3) | Payroll/tax/exports deferred | PB-02 proofs storage | REQUIRES HUMAN BUSINESS VALIDATION |
| FR01–FR30 / FD01–FD25 (faculty dash ns) | FACULTY_COMPENSATION_REPORTING; DASHBOARD | Faculty compensation | FC reports + dashboard strip | No P&L; historical as-of deferred; FR29–30 exports/P&L deferred | FC reporting roles | faculty compensation reporting/dashboard | p019-b5a / b6a; test_p022_b3_expense_faculty_uat.py | C77–C80; C115; EF45–EF46 | UAT-FCOMP-*; UAT-DASH-* | Metrics match FC domain | TECHNICAL PASS — PENDING HUMAN REVIEW (B3 faculty reports/dashboard) | P&L/exports deferred | — | REQUIRES HUMAN BUSINESS VALIDATION |
| FI01–FI25 (integration catalogue C82) | UNIFIED_FINANCE_INTEGRATION_SPECIFICATION | Unified finance | Integration business rules | Reuse authoritative services; unavailable≠zero; FI17 no inferred student Centre; FI12 historical as-of deferred | Independent domain permissions | unified_financial_* services | p020-* acceptance; p022-b4 | C82–C96; C116 | UAT-UFIN-001…050 | Envelopes/availability correct | TECHNICAL PASS — PENDING HUMAN REVIEW | FI12/FI18 historical deferred | FI17 student Centre | REQUIRES HUMAN BUSINESS VALIDATION |
| FI01–FI18 (P020 BA orchestration ns) | P020_REQUIREMENTS_TRACEABILITY_MATRIX | Unified finance | BA orchestration / integrity | Distinct from integration FI01–FI25; FI18 / UF-DIFF-RP / EXP / GL deferred markers | UF viewers | evaluate_metric + domain services | test_p020_ba_acceptance.py; p022-b4 | C96; p020-ba; C116 | UAT-UFIN-*; UAT-E2E-* | Orchestration rules hold on UAT DB | TECHNICAL PASS — PENDING HUMAN REVIEW | UF-DIFF-RP / GL / exports deferred | F-PG-01 / PB-01 | REQUIRES HUMAN BUSINESS VALIDATION |
| UF-B1-01…20 / UF-* metrics / UR01–UR30 | UNIFIED_FINANCE_FOUNDATION; ACTIVITY; BALANCE; REPORTING | Unified finance | Foundation + metric catalogue + reports | UF-DIFF-RP deferred envelope; no exports; Centre slice rules | UF reporting roles | METRIC_REGISTRY; unified_financial_reports.py | p020-b1…b6 / ba; p022-b4 | C84–C95; C116 | UAT-UFIN-*; UAT-DASH-* | Registered metrics behave; deferred not completed amounts | TECHNICAL PASS — PENDING HUMAN REVIEW | UF-DIFF-RP | PB-01 | REQUIRES HUMAN BUSINESS VALIDATION |
| SEC-SR05…SR40 | P021_CONSOLIDATED_SECURITY… | Security | Remaining architecture controls | CSRF/safe render/SQLi/session; MFA deferred SR27; PG concurrency blocked SR13/35 | All roles (negative tests) | middleware; helpers; production.py | p021-b6; p021-ba; p022-b5 | C109–C111; C117 | UAT-UX-*; UAT-CENTRE-*; UAT-AUTH-* | Negative security checks pass in isolated UAT | TECHNICAL PASS (B5 representative) — PENDING HUMAN REVIEW | SR27 MFA deferred | PB-01,03,04,05 | IN SCOPE — ISOLATED UAT |
| FS01–FS48 | P021_B5_PRIVATE_FILE_SECURITY_SPECIFICATION | Security / files | Private file + receipt delivery authZ | FS40–42 prod storage partial/blocked | Object-scoped roles | confidential_delivery; upload validation | p021-b5; BA FILE; p022-b5 | C107–C108; C117 | UAT-RCT-*; UAT-EXP-*; UAT-UX-* | Denied downloads stay denied | TECHNICAL PASS (B5 representative) — PENDING HUMAN REVIEW | Prod object storage | PB-02 / PB-07 | IN SCOPE — ISOLATED UAT |
| AP01–AP56 | P021_B6_APPLICATION_SECURITY_SPECIFICATION | Security / app | App + production configuration controls | Deployed HTTPS/HSTS/logging verify pending | Ops + eng | production settings; headers; logging | p021-b6; p022-b5 | C109–C110; C117 | UAT-UX-* (app-observable portion) | App-level controls observable where applicable in UAT | TECHNICAL PASS (application-level) — PENDING HUMAN REVIEW | Deployed verify pending | PB-03…PB-06, PB-11 | INFRASTRUCTURE VERIFICATION PENDING |
| Responsive UX (accepted UI packs) | DESIGN_SYSTEM; module browser packs | Responsive | Layouts readable at approved widths | No new design system; record viewports (UA25) | All UAT executors | Bootstrap 5 templates/CSS | Historical browser packs (dev only) | Module B*A browser evidence; p022-b5 | UAT-UX-001…020 | No blocking overflow on exercised screens | TECHNICAL PASS (B5) — PENDING HUMAN REVIEW | A11Y not certified | — | REQUIRES HUMAN BUSINESS VALIDATION |
| UF-DIFF-RP | P020 RTM | Unified finance | Receivables−payables difference | Deferred envelope — absence as completed amount is expected | N/A | registry deferred marker | BA MET | C83/C88 | — (exclusion) | Not shown as completed amount | APPROVED DEFERRED FUNCTIONALITY | Deferred by design | — | DEFERRED |
| MFA / SSO / Remember Me / self-service reset | C17; SR27; M6 | Auth | Stronger auth factors | Out of R1 UI | N/A | Not implemented | — | C17 | — | Must not be raised as UAT defect | APPROVED DEFERRED FUNCTIONALITY | Deferred | — | DEFERRED |
| Exports CSV/XLSX/PDF | EX22; RE25; FC20; FR29; WS11; P020 EXP | Cross-module | Bulk exports | Deferred across modules | N/A | No export endpoints | — | module C## | — | Absence is expected | APPROVED DEFERRED FUNCTIONALITY | Deferred | — | DEFERRED |
| Payroll / tax / GL / bank / P&L | C81; P020 GL; FR30; B10/B11 | Finance | Accounting subsystems | Out of R1 | N/A | Not implemented | — | C81/C96 | — | Not defects | NOT EXECUTED | Out of R1 | — | OUT OF RELEASE 1 SCOPE |
| Live MOT / external register cutover | C31; receipt gates | Receipts | Operational MOT issuance | Fail-closed; cutover unauthorized | Director/Ops | RECEIPT_* flags False | CK-issuance BA; p022-b2; p022-ba | C31; PB-08 | UAT-RCT-* (negative) | Operational issuance remains blocked | BLOCKED BY INFRASTRUCTURE — cutover pending | Cutover pending | PB-08 | INFRASTRUCTURE VERIFICATION PENDING |
| Operational fee-schedule ACTIVE activation | RC16 / OD22 | Fee schedules | Go-live schedule activation | Fail-closed by design until authorized | Director/Admin | schedule_activation_is_ready False | B2A guard; p022-b2; p022-ba | C38–C39 | UAT-DUES-* (expected block) | Activation denied is PASS for R1 UAT | TECHNICAL PASS (activation remains blocked) — PENDING HUMAN REVIEW | Authorization not granted | Business activation auth | IN SCOPE — ISOLATED UAT |
| Certificates / enquiry multi-course (B12/B2) | DECISION_LOG B2/B12 | Certificates / Enquiry | Cert app; multi-course timings | Out of R1 / deferred model change | N/A | certificates app empty; enquiry single-course | — | open B## | — | Not defects | NOT EXECUTED | Deferred/out | — | OUT OF RELEASE 1 SCOPE |
| Student Centre attribution backfill | FI17 | Unified finance / Centre | Centre-sliced student receivables | UNAVAILABLE when attribution absent — not zero | UF viewers | evaluate_metric availability | p020-b4; p021-b3; p022-b4 | C90–C91; C103–C104 | UAT-UFIN-*; UAT-CENTRE-* | Shows unavailable not fabricated zero | APPROVED DEFERRED FUNCTIONALITY | Backfill deferred | — | DEFERRED |

---

## 5. Production blockers linkage (all OPEN)

PB-01…PB-11 remain **OPEN** per `docs/P021_PRODUCTION_BLOCKER_REGISTER.md`. Isolated UAT may proceed without clearing infra PBs; **PB-09** (business UAT sign-off) is owned by P022 execution/BA, not by this planning matrix alone. **PB-08** blocks live MOT scenarios (synthetic path still allowed). **PB-10** blocks deploy.

---

## 6. B1 technical overlay (D-P022-05 / C113)

| Item | Value |
| --- | --- |
| IO controls | IO01–IO40 verified; definitions unchanged |
| B1 scenarios | 165 technical PASS; human review PENDING on every row |
| Evidence | `docs/verification/p022-b1/`; `docs/P022_B1_*.md` |

## 6b. B2 technical overlay (D-P022-06 / C114)

| Item | Value |
| --- | --- |
| SF controls | SF01–SF50 verified; definitions do not replace P015–P017 rules |
| B2 scenarios | 165 technical PASS; human review PENDING on every row |
| Recon | Sampled mandatory scenarios variance **0.00** |
| Evidence | `docs/verification/p022-b2/`; `docs/P022_B2_*.md` |
| Later waves | UFIN, CENTRE and UX technically executed in B4, B5 and BA; human review pending |

## 6c. B3 technical overlay (D-P022-07 / C115)

| Item | Value |
| --- | --- |
| EF controls | EF01–EF50 verified; definitions do not replace EX01–EX22, EX20, C59, C68, or P018/P019 rules |
| B3 scenarios | 120 technical PASS; human review PENDING on every row |
| Overlays | 41 letter workflows PASS; non-additive |
| Recon | Recorded B3 reconciliation rows variance **0.00** |
| EX20 | Faculty compensation remains separate from ordinary Expense and ExpensePayment records |
| Evidence | `docs/verification/p022-b3/`; `docs/verification/p022-b3a/`; `docs/P022_B3_*.md` |
| Defects | None opened |
| Later waves | UFIN and consolidated UX technically executed; human review pending |

---

## 7. Hard statements

**B1 TECHNICAL EXECUTION ACCEPTED (C113).**  
**B2 TECHNICAL EXECUTION ACCEPTED (C114).**  
**B3 TECHNICAL EXECUTION ACCEPTED (C115).**  
**B4 TECHNICAL EXECUTION ACCEPTED (C116).**  
**FORMAL HUMAN BUSINESS UAT SIGN-OFF STILL PENDING.**  
**B5 TECHNICAL EXECUTION ACCEPTED (C117).**  
**BA TECHNICAL CONSOLIDATION ACCEPTED (C118).**
**HUMAN BUSINESS ACCEPTANCE PENDING REVIEW.**
**UAT NOT ACCEPTED FROM REGRESSION ALONE.**  
**PRODUCTION NOT AUTHORIZED.**  
**NEON / LIVE MOT / OPERATIONAL SCHEDULE ACTIVATION NOT AUTHORIZED.**
