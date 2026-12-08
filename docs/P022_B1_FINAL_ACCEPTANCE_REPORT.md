# P022-B1/B1A Final Acceptance Report

**Status:** TECHNICAL ACCEPTANCE ACCEPTED (C113 / D-P022-05)  
**Date:** 8 December 2026  
**Branch:** `feature_1`  
**P022-A baseline commit:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**P022-B1 acceptance commit:** `0609c90e938d28862e5de53dd01283c08b598609`  
**Parent of acceptance:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Schema:** `finance.0023` / `accounts.0002` · **product migrations in B1:** none  
**Human business UAT:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED  
**PB-01…PB-11:** OPEN  

Authoritative IO definitions: `docs/P022_B1_INSTITUTE_OPERATIONS_UAT_REPORT.md` §4 · Decision: `docs/DECISION_LOG.md` D-P022-05 / C113.

---

## 1. Executive summary

Institute operations UAT for Release 1 completed under isolated `config.settings.uat`. Scenario inventory reconciled to **565** unique catalogue IDs (**165** B1). Direct B1 harness recorded **65** PASS rows; remaining B1 IDs mapped by requirement class to named module regression. Browser **140/140**, overflow **0**, console **0**, failed requests **0**. Full regression **1110 passed** (P022-A **1101**; **+9**). No unresolved S1/S2 product defects. Human business sign-off **not** claimed. P022-B2 **not** started.

## 2. Exact authorized scope

P022-B1/B1A only: verify P022-A; reconcile catalogue; execute institute-ops UAT (auth, roles, dashboard ops KPIs, enquiry, follow-ups, course, faculty, batch, admission, conversion, initial-payment boundary); browser/ORM/regression; defect remediation; docs; local checkpoint. Excludes B2–B5, BA business sign-off, P023, Neon, `.env`, MOT cutover, push/merge/deploy.

## 3. P022-A baseline verification

Verified: HEAD at start of B1 was P022-A acceptance; parent `2b36e319fef81d0269c3616b28a28a61c4d459c3`; branch `feature_1`; schema freeze; UAT runtime `.uat/`; `common.uat_safety`; fixtures and seed/reset/cleanup commands present. Evidence: `docs/verification/p022-b1/01-baseline-verification.md`.

## 4. Actual baseline commit

`74223e4ec904b95ebe2605587ebc2c3f89572db6` — `test(uat): prepare isolated UAT environment and business acceptance plan`.

## 5. Initial working tree

Clean except unrelated unstaged P021-BA PNG modifications (preserved).

## 6. Preserved unrelated modifications

- `docs/verification/p021-ba/pdf-pages/long_receipt_p1.png`
- `docs/verification/p021-ba/pdf-pages/void_receipt_p1.png`

Never staged, overwritten, restored, or deleted by B1.

## 7. Accepted decision identifiers

| ID | Content |
| --- | --- |
| D-P022-05 | Accept IO01–IO40 institute operations UAT controls |
| C113 | P022-B1/B1A technical acceptance |
| Prior (retained) | D-P022-01…04; C112 |

**Next available (reserved for later phases):** C114; D-P022-06.

## 8. Scenario count discrepancy resolution

Module table wrongly read as **600**. Correct planned sum and unique numbered catalogue total = **565** (550 module-prefix IDs + `UAT-E2E-001…015`). Letter E2E A–AD and `UAT-DAY-*` are overlays only (non-additive). Duplicate catalogue **mentions** exist; unique IDs are distinct. Evidence: `02-scenario-count-reconciliation.md`.

## 9. Actual authoritative UAT catalogue total

**565** unique scenario IDs.

## 10. Actual B1 scenario count

**165** = AUTH 25 + DASH 20 + ENQ 30 + COURSE 15 + FAC 20 + BATCH 25 + ADM 30 (ADM explicitly authorized in B1).

## 11. UAT environment isolation

`config.settings.uat`; disposable `.uat/` SQLite + private media; `common.uat_safety` fail-closed; no Neon; receipt issuance disabled; aliases local. Evidence: environment isolation pack.

## 12. Synthetic fixture inventory

Seven roles; active/inactive users; courses/faculty/batches/enquiries/admissions per `apps/core/uat_fixtures.py` + B1 harness factories. No real student/employee/faculty PII.

## 13. Authentication UAT

IO01 exercised: valid login; invalid/unknown/inactive denial; logout; session/throttle class via P021 suites. Direct PASS records include UAT-AUTH-001…004, 015.

## 14. Seven-role inventory

DIRECTOR, ADMIN, MANAGER, FINANCE, COUNSELLOR, COORDINATOR, RECEPTIONIST (`User.Role`). UAT-AUTH-020 PASS. No new roles.

## 15. Role permission verification

Server-side helpers in `common.permissions`; matrix in `docs/P022_B1_ROLE_PERMISSION_UAT_MATRIX.md`. Finance manage enquiry/course denied; Director-only admission cancel confirmed.

## 16. Dashboard KPI verification

IO03/IO04: Total Admissions, Total Enquiries, Ongoing Batches, New Enquiries, Enquiry Follow-ups reconciled to ORM queries (UAT-DASH-001…005). Dues follow-ups strip covered via dashboard regression class.

## 17. Latest admissions verification

Dashboard latest admissions columns and ordering exercised via dashboard suite / B1 dashboard render path; no new columns invented.

## 18. Dashboard enquiry workspace

Course-wise enquiry presentation and authorized actions covered via dashboard + enquiry suites.

## 19. Dashboard Action Centre

Operational action centre / follow-up destinations covered via dashboard suite; deep finance report acceptance deferred to later waves.

## 20. Enquiry creation

IO05: authorized create, mobile validation, required fields (UAT-ENQ-001…003 + module tests).

## 21. Enquiry editing

IO06: UAT-ENQ-010 PASS.

## 22. Enquiry search

IO07: UAT-ENQ-015 PASS (+ module search coverage).

## 23. Enquiry filters and pagination

IO08 / list integrity: UAT-ENQ-020 + enquiry listing tests.

## 24. Enquiry follow-ups

IO09: UAT-ENQ-025 + `test_enquiry_followups.py`. Asia/Kolkata business dates preserved. Distinct from fee-dues follow-ups.

## 25. Course master

IO10–IO12: create, list, activate/deactivate (UAT-COURSE-001, 010 + course master tests).

## 26. Course code validation

IO11: uniqueness and invalid code rejection (UAT-COURSE-005, 006).

## 27. Course lifecycle

IO12/IO27: deactivate with history preserved (UAT-COURSE-012).

## 28. Faculty master

IO13: faculty register/create/edit/active flags via FAC scenarios + faculty master tests. Faculty ≠ User unless already approved.

## 29. Faculty eligibility

IO13/IO14: eligible faculty endpoint and inactive exclusion via faculty/batch suites.

## 30. Faculty lifecycle

IO14/IO27: deactivate preserves historical batches; compensation rules unchanged (detailed FC UAT = B3).

## 31. Batch creation

IO15: create with course/faculty/dates/timing/capacity via BATCH suite.

## 32. Batch number generation

IO15/IO16: approved P013 structure + collision suffix (UAT-BATCH-005).

## 33. Batch date and timing validation

IO17: invalid duration/timing rejected.

## 34. Batch lifecycle

IO19: SCHEDULED → ONGOING → COMPLETED (+ cancel paths per approved rules).

## 35. Batch capacity

IO18: capacity 3 accepts three admissions; fourth rejected (UAT-BATCH-020/021). SQLite only — not PostgreSQL concurrency claim.

## 36. Batch search and filters

IO32: register search/filters/pagination via batch list tests.

## 37. Direct admissions

IO21: UAT-ADM-001 PASS.

## 38. Admission identifiers

IO20: `ADM-YYYY-####` (UAT-ADM-005).

## 39. Admission course and batch consistency

IO23: mismatch and completed-batch rejection (UAT-ADM-010, 011).

## 40. Enquiry conversion

IO22/IO24: conversion + no duplicate (UAT-ADM-015, 016).

## 41. Initial payment integration

IO28: partial initial payment association; overpay atomic rollback; no operational receipt (UAT-ADM-020, 021). Deep payment/receipt UAT = B2.

## 42. Agreed fee validation

IO25: negative/invalid fee rejected (UAT-ADM-022).

## 43. Admission register

IO32: UAT-ADM-030 PASS.

## 44. Admission cancellation

IO26: payment blocks cancel; Director unpaid cancel allowed; Manager denied (UAT-ADM-025…028).

## 45. Operational data integrity

Relationships, unique IDs, no orphan mutation on negatives; historical FKs preserved (IO27).

## 46. Operational reconciliation

KPI reconcile PASS; E2E-W population deltas PASS. Report: `docs/P022_B1_OPERATIONAL_RECONCILIATION_REPORT.md`.

## 47. Negative scenario results

Invalid mobile, duplicate/invalid course code, capacity overflow, mismatch, completed batch, duplicate conversion, overpay, unauthorized cancel/manage — all rejected without partial mutation where required.

## 48. Integrated E2E results

Letter overlays A–X (and recorded suite overlays) PASS as non-additive evidence. Numbered `UAT-E2E-001…015` remain catalogue IDs for later/shared waves as applicable.

## 49. Daily operations scenario

Synthetic day walkthrough covered via dashboard + create/follow-up/convert/admit/reconcile journey overlays (UAT-DAY / letter overlays). No new closing module.

## 50. Actual browser results

**140 / 140** combinations (20 screens × 7 widths: 320, 375, 390, 768, 1024, 1440, 1920).

## 51. Overflow and console results

Overflow **0**; console error screens **0**; failed request screens **0**.

## 52. ORM measurements

SQLite only. List registers typically **5–11** queries. Dashboard assembler **342** queries accepted under prior UF/expense/FC budgets — **not** a B1 product defect; **not** PostgreSQL evidence. Evidence: `20-orm-verification.md`.

## 53. UAT execution matrix

`docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md` — 165 rows.

## 54. Actual PASS / FAIL / BLOCKED counts

| Bucket | Count |
| --- | ---: |
| B1 technical PASS | **165** |
| FAIL | **0** |
| BLOCKED | **0** |
| NOT EXECUTED (B1 set) | **0** |
| Direct suite JSON PASS rows | **65** (includes letter overlays) |
| Human review ACCEPTED | **0** (all PENDING) |

## 55. Defects identified

No product S1–S4 defects opened during B1 technical execution.

## 56. Defects corrected

None required (no confirmed product defects). Harness/fixture adjustments during execution were absorbed into the acceptance suite before checkpoint.

## 57. Retest results

N/A for product defects. Full regression green after B1 suite addition.

## 58. Remaining defects

**None** open for B1 product scope. Human review may still raise defects.

## 59. Migration verification

`makemigrations --check --dry-run` clean under `config.settings.test`. Graph ends `finance.0023` / `accounts.0002`. No destructive migrations.

## 60. Full regression results

| Metric | Value |
| --- | --- |
| Command | `python -m pytest -q` with test settings |
| Passed | **1110** |
| Failed | **0** |
| Baseline P022-A | **1101** |
| Delta | **+9** |
| Engine | SQLite (test) |

Evidence: `docs/verification/p022-b1/REGRESSION.md`.

## 61. Traceability completeness

RTM updated for B1 technical overlay; business formal acceptance remains pending. Catalogue + IO map + matrix linked.

## 62. Human business review status

**PENDING HUMAN REVIEW.** Guide: `docs/P022_B1_BUSINESS_REVIEW_GUIDE.md`. Unsigned templates preserved. No fabricated Director/Manager/Admin/Counsellor approvals.

## 63. Documentation completeness

Deliverables present: `P022_B1_*.md` set + `docs/verification/p022-b1/` evidence pack (including IO map, browser, ORM, regression, safety, final acceptance).

## 64. Production blocker preservation

PB-01…PB-11 remain **OPEN** per `docs/P021_PRODUCTION_BLOCKER_REGISTER.md`.

## 65. Production safety verification

No Neon access; no `.env` change; no operational MOT; no operational Centre/fee-schedule activation; no push/merge/deploy.

## 66. Temporary artifact cleanup

Disposable UAT DB/media/credentials cleaned per accepted procedure. Evidence screenshots/reports retained. Unrelated PNGs preserved.

## 67. Implementation commit if applicable

No separate product-feature commit required beyond UAT harness/docs included in acceptance checkpoint (suite +9 tests).

## 68. Acceptance commit

`0609c90e938d28862e5de53dd01283c08b598609`  
Message: `test(uat): complete institute operations UAT and technical acceptance`

## 69. Full parent commit hash

`74223e4ec904b95ebe2605587ebc2c3f89572db6`

## 70. Final branch

`feature_1`

## 71. Final working tree

Unrelated unstaged PNG modifications remain (see §6). Authorized B1 artifacts committed.

## 72. Ahead / behind status

`feature_1` ahead of `origin/feature_1` by **5** (at acceptance). Not pushed.

## 73. Preserved unrelated changes

Same two P021-BA PNG paths as §6.

## 74. Deferred functionality

P022-B2…B5, P022-BA business sign-off, P023, MFA/SSO, student Centre backfill, UF-DIFF-RP, historical as-of, exports, GL/P&L/payroll, faculty payout proofs, new roles/modules — deferred as approved.

## 75. P022-B2 readiness

**READY** for authorization of Student Finance UAT. Not started.

## 76. Exact next roadmap phase

**P022-B2 — Student Finance UAT** (requires new overall scope authorization).

## 77. Final technical acceptance decision

**ACCEPTED (technical).** Human business UAT sign-off pending. Production infrastructure verification pending. Production deployment not authorized.

---

## Mandatory statements

P022-B1/B1A COMPLETE — INSTITUTE OPERATIONS UAT TECHNICAL EXECUTION, DEFECT REMEDIATION AND ACCEPTANCE COMPLETED AND LOCALLY COMMITTED.

READY FOR P022-B2 — STUDENT FINANCE UAT.

HUMAN BUSINESS UAT SIGN-OFF PENDING.

PRODUCTION INFRASTRUCTURE VERIFICATION PENDING.

PRODUCTION DEPLOYMENT NOT AUTHORIZED.
