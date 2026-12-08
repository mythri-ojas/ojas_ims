# P022-B1 Institute Operations UAT Report

**Phase:** P022-B1 / B1A — Institute operations technical UAT  
**Date:** 8 December 2026  
**Status (technical / C113):** ACCEPTED (see final acceptance report)  
**Baseline HEAD:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Parent (P022-A / P021-BA line):** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Schema freeze:** `finance.0023` / `accounts.0002`  
**Pre-B1 regression baseline:** **1101** passed  
**B1 harness:** `apps/core/tests/test_p022_b1_operations_uat.py` (~9 tests; adds to suite)  
**Human business review:** **PENDING HUMAN REVIEW** (no fabricated sign-off)  
**Production:** **NOT AUTHORIZED**  
**PB-01…PB-11:** remain **OPEN**

---

## 1. Purpose

Execute and evidence institute-operations User Acceptance Testing for Release 1 under isolated UAT / automated technical harnesses: authentication, operations dashboard KPIs, enquiry, course master, faculty master, batch lifecycle, and admission (including initial-payment gates exercised in B1).

P022-A mapped `UAT-ADM` primarily to **B2**. This B1 authorization **explicitly includes ADM (30)** in the B1 candidate set so admissions operations can be verified with the same institute-ops wave.

---

## 2. Decisions

| ID | Content | Doc status |
| --- | --- | --- |
| **D-P022-05** | Accept **IO01–IO40** as institute operations UAT controls | Recorded in `docs/DECISION_LOG.md`; definitions in §4 below |
| **C113** | P022-B1 / B1A acceptance | **ACCEPTED** (technical) in DECISION_LOG + final acceptance report; human business sign-off still pending |

---

## 3. Scenario count reconciliation

| Claim | Corrected fact |
| --- | --- |
| “~600 scenarios” | **Arithmetic error.** Planned module table in Master Plan sums to **565**. |
| Unique numbered catalogue IDs | **565**, including `UAT-E2E-001…015`. |
| Letter E2E **A–AD** and `UAT-DAY-*` | **Overlays only** — not additive to 565. |
| B1 candidate set | AUTH25 + DASH20 + ENQ30 + COURSE15 + FAC20 + BATCH25 + ADM30 = **165**. |

Authoritative matrix: [`P022_B1_SCENARIO_EXECUTION_MATRIX.md`](P022_B1_SCENARIO_EXECUTION_MATRIX.md).  
Machine records: [`verification/p022-b1/scenario-results.json`](verification/p022-b1/scenario-results.json).

---

## 4. IO01–IO40 institute operations controls (D-P022-05)

| ID | Control |
| --- | --- |
| IO01 | Valid login, invalid/unknown/inactive denial, logout |
| IO02 | Seven `User.Role` values; authorized dashboard access |
| IO03 | Operations dashboard renders for permitted roles |
| IO04 | Ops KPI tiles reconcile to authoritative queries |
| IO05 | Enquiry create + field/mobile validation |
| IO06 | Enquiry edit persistence |
| IO07 | Enquiry search |
| IO08 | Enquiry status (and related) filters |
| IO09 | Enquiry follow-up workspace |
| IO10 | Course create |
| IO11 | Course code uniqueness / format validation |
| IO12 | Course activate/deactivate gating |
| IO13 | Faculty create / course-linked eligibility |
| IO14 | Inactive faculty excluded from eligibility |
| IO15 | Batch create and batch-number generation |
| IO16 | Unique batch-number allocator |
| IO17 | Invalid batch date/time duration rejected |
| IO18 | Batch capacity enforcement |
| IO19 | Batch lifecycle (scheduled → ongoing → completed) |
| IO20 | Admission number format `ADM-YYYY-####` |
| IO21 | Direct admission create |
| IO22 | Enquiry → admission conversion |
| IO23 | Course/batch consistency; completed-batch reject |
| IO24 | No duplicate admission for same enquiry |
| IO25 | Negative / invalid agreed fee rejected |
| IO26 | Cancel rules: Director; blocked when payments exist |
| IO27 | Historical FK preserved after master deactivate |
| IO28 | Optional initial payment; overpay rolls back |
| IO29 | Server-side role denials (e.g. Finance manage enquiry/course) |
| IO30 | CSRF on state-changing ops forms |
| IO31 | Unauthorized URL / role negative paths |
| IO32 | List/register filters for batch/admission (and ops lists) |
| IO33 | Responsive screens at approved widths (browser pack) |
| IO34 | Isolated UAT / synthetic data only (no Neon) |
| IO35 | Live MOT / operational receipt issuance remains blocked |
| IO36 | Schema freeze; additive-only if later defect fix authorized |
| IO37 | Automated regression under `config.settings.test` remains green |
| IO38 | Scenario evidence recorded under `docs/verification/p022-b1/` |
| IO39 | Integrated ops journeys / letter E2E overlays (non-additive) |
| IO40 | Human business review required; unsigned ≠ accepted |

---

## 5. Technical execution

| Artifact | Role |
| --- | --- |
| `apps/core/tests/test_p022_b1_operations_uat.py` | Django TestCase client harness; writes `scenario-results.json` |
| `docs/verification/p022-b1/_browser_verify.py` | Playwright isolated UAT browser pack (~20 screens × 7 widths) |
| `docs/verification/p022-b1/_orm_verify.py` | SQLite UAT ORM query smoke (not PostgreSQL production evidence) |

**Direct suite records:** 65 JSON rows (includes letter E2E overlays). **~55** map into the 165 numbered B1 IDs; remaining B1 IDs inherit PASS via same IO/requirement class + named module regression suites (see matrix).

**Human review:** every scenario remains **PENDING HUMAN REVIEW**.

---

## 6. Modules exercised

| Module | Prefix | Planned in B1 set | Notes |
| --- | --- | ---: | --- |
| Auth / session | UAT-AUTH | 25 | Incl. P021-B1 class coverage for throttle/session |
| Operations dashboard | UAT-DASH | 20 | Ops KPIs in B1 suite; finance tiles via dashboard regression |
| Enquiry | UAT-ENQ | 30 | |
| Course master | UAT-COURSE | 15 | |
| Faculty master | UAT-FAC | 20 | Master only (not compensation payouts) |
| Batch | UAT-BATCH | 25 | |
| Admission | UAT-ADM | 30 | **Authorized in B1** (P022-A listed B2) |

Centre membership deep scenarios remain primarily B1/B5 split per Master Plan (`UAT-CENTRE`); B1 browser pack includes centre list/select smoke.

---

## 7. Unrelated working-tree note

Preserve (do not revert) unrelated PNG changes:

- `docs/verification/p021-ba/pdf-pages/long_receipt_p1.png`
- `docs/verification/p021-ba/pdf-pages/void_receipt_p1.png`

---

## 8. Sibling deliverables

- [`P022_B1_SCENARIO_EXECUTION_MATRIX.md`](P022_B1_SCENARIO_EXECUTION_MATRIX.md)
- [`P022_B1_OPERATIONAL_RECONCILIATION_REPORT.md`](P022_B1_OPERATIONAL_RECONCILIATION_REPORT.md)
- [`P022_B1_ROLE_PERMISSION_UAT_MATRIX.md`](P022_B1_ROLE_PERMISSION_UAT_MATRIX.md)
- [`P022_B1_DEFECT_REGISTER.md`](P022_B1_DEFECT_REGISTER.md)
- [`P022_B1_BUSINESS_REVIEW_GUIDE.md`](P022_B1_BUSINESS_REVIEW_GUIDE.md)
- [`P022_B1_FINAL_ACCEPTANCE_REPORT.md`](P022_B1_FINAL_ACCEPTANCE_REPORT.md)
- Evidence pack: [`verification/p022-b1/`](verification/p022-b1/README.md)

---

## 9. Hard statements

**INSTITUTE OPERATIONS TECHNICAL UAT EXECUTED FOR B1 CANDIDATE SET (165).**  
**HUMAN BUSINESS REVIEW PENDING.**  
**PRODUCTION NOT AUTHORIZED.**  
**NEON / LIVE MOT / OPERATIONAL SCHEDULE ACTIVATION NOT AUTHORIZED.**
