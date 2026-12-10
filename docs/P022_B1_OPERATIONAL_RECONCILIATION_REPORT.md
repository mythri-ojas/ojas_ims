# P022-B1 Operational Reconciliation Report

**Phase:** P022-B1 / B1A  
**Baseline HEAD:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Parent:** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Evidence:** `docs/verification/p022-b1/scenario-results.json`  
**Human review:** **PENDING HUMAN REVIEW**  
**Production:** **NOT AUTHORIZED**

---

## 1. Purpose

Reconcile institute-operations counts and identifiers exercised in B1 against authoritative ORM/query expectations. Financial deep reconciliation (full dues aging, unified envelopes) remains owned by later P022 waves; B1 covers ops KPI and admission initial-payment outstanding math only where in scope.

---

## 2. Dashboard KPI reconciliation (IO03 / IO04)

| Check | Method | Result |
| --- | --- | --- |
| Total Enquiries | `Enquiry.objects.count()` vs dashboard KPI | PASS — `UAT-DASH-001` |
| New Enquiries | status=`NEW` count | PASS — `UAT-DASH-001` / `004` |
| Ongoing Batches | status=`ONGOING` count | PASS — `UAT-DASH-001` / `003` |
| Total Admissions | active admissions count | PASS — `UAT-DASH-001` / `002` |
| Enquiry Follow-ups | overdue follow-up queryset | PASS — `UAT-DASH-001` / `005` |
| Dashboard render | HTTP 200 + tile labels | PASS — `UAT-DASH-010` |

Builder: `apps.core.dashboard.build_dashboard_context`.

---

## 3. Population delta reconciliation (`UAT-E2E-W`)

Synthetic ops population exercise recorded expected deltas:

| Metric | Expected delta pattern | Technical status |
| --- | --- | --- |
| Enquiries | +5 | PASS |
| New enquiries | +3 | PASS |
| Active admissions | +3 | PASS |
| Ongoing batches | +2 | PASS |

Exact before/after payloads are in `scenario-results.json` under `UAT-E2E-W`.

---

## 4. Identifier / rule reconciliation

| Rule | Evidence scenario | Actual (representative) |
| --- | --- | --- |
| Admission number `ADM-YYYY-####` | UAT-ADM-005 | e.g. `ADM-2026-0001` |
| Batch number allocator uniqueness | UAT-BATCH-005 | suffix allocation (e.g. `-02`) |
| Course code 2-letter uniqueness | UAT-COURSE-005 / 006 | duplicate/invalid rejected |
| Capacity hard stop | UAT-BATCH-020 / 021 | 3 ok; 4th `ValidationError` |
| Course/batch mismatch | UAT-ADM-010 | `ValidationError` |
| Completed batch blocked | UAT-ADM-011 | `ValidationError` |
| Conversion uniqueness | UAT-ADM-016 | `count=1` |
| Initial payment outstanding | UAT-ADM-020 | `2500/7500` |
| Overpay atomic rollback | UAT-ADM-021 | no admission row |
| Cancel with payment blocked | UAT-ADM-025 | remains ACTIVE |
| Director cancel unpaid | UAT-ADM-026 / 027 | CANCELLED |

---

## 5. What this report does **not** claim

- Full student-finance dues aging / schedule ACTIVE activation (B2+)
- Expense / faculty compensation / unified-finance envelope reconciliation (B3–B4)
- Production Neon totals
- Human business acceptance of KPI wording or operational thresholds

---

## 6. Hard statements

**OPS KPI AND IDENTIFIER RECONCILIATION TECHNICALLY PASS FOR EXERCISED B1 CASES.**  
**HUMAN REVIEW PENDING.**  
**PRODUCTION NOT AUTHORIZED.**
