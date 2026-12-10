# P022 UAT Financial Reconciliation Specification

**Phase:** P022-A (specification only — **not executed**)  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Test Data](P022_UAT_TEST_DATA_SPECIFICATION.md) · [Scope](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md)  
**Authoritative money rules:** Accepted finance/UF specs + C26–C96; do not invent new formulas  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Purpose

Define how UAT executors prove that **displayed** financial figures match **authoritative Django sources** on the disposable UAT database. This is business reconciliation on synthetic data — not GL, bank, P&L, or production MOT cutover.

P021-BA already ran development harness reconciliation (`docs/verification/p021-ba/19-financial-reconciliation.md`). P022 repeats **business-observable** checks with seeded UAT personas.

---

## 2. Authoritative sources (do not bypass)

| Domain | Source of truth | Notes |
| --- | --- | --- |
| Student collections | `Payment` rows (POSTED / reversed per rules) | Receipts are not collections |
| Ordinary expenses | `ExpensePayment` (and expense workflow states) | Draft ≠ paid |
| Faculty compensation | Entitlements + `FacultyCompensationPayout` | Agreement ≠ payout |
| Unified activity | `unified_financial_activity` metrics | Gross/valid/rev/net per C86 |
| Unified balances | `unified_financial_balances` | Exclude deferred UF-DIFF-RP |
| Centre slice | Centre-aware UF services | Student Centre may be unavailable (≠ zero) |
| Dues / outstanding | Fee dues services (P017) | Fail-closed activation expected |

Money uses `Decimal`. Presentation may use Indian grouping; storage remains Decimal.

---

## 3. Seed baseline expected relationships

Using `seed_uat_synthetic` fixtures (reference date = local seed date):

| Check ID | Statement | Method |
| --- | --- | --- |
| FR-SEED-01 | Partial student posted collection = 10000.00 | Sum POSTED payments on partial admission |
| FR-SEED-02 | Settled student posted collection = 8500.00 | Sum POSTED payments on settled admission |
| FR-SEED-03 | Unpaid student posted collection = 0.00 | No POSTED payments |
| FR-SEED-04 | Outstanding on partial = agreed 25000 − 10000 = 15000 | Dues/outstanding service or admission balance helper |
| FR-SEED-05 | Outstanding on settled = 0.00 | Same |
| FR-SEED-06 | Rent draft expense is not a payment | No ExpensePayment for draft-only title |
| FR-SEED-07 | Synthetic remarks present | Remarks contain synthetic fee note |

**Status:** all FR-SEED-* **NOT EXECUTED** in P022-A (spec only).

---

## 4. Scenario-time reconciliation catalogue

Execute during B2–B4 (and BA sample). Mark results on evidence sheets — do not mark PASS here.

### 4.1 Student payments & receipts

| Check ID | Rule |
| --- | --- |
| FR-PAY-01 | New POSTED payment increases collections by exact amount |
| FR-PAY-02 | Reverse reduces valid/net per accepted reversal rules; audit retained |
| FR-PAY-03 | Fee-change after payment follows accepted gates only |
| FR-RCT-01 | Synthetic receipt path does not require operational MOT |
| FR-RCT-02 | With issuance false / register unverified, operational MOT remains blocked |
| FR-RCT-03 | Receipt reprint does not create a new collection |

### 4.2 Dues & follow-up

| Check ID | Rule |
| --- | --- |
| FR-DUES-01 | Outstanding equals agreed − valid collections (per P017 rules) |
| FR-DUES-02 | Overdue/aging buckets match dues service, not spreadsheet guess |
| FR-DUES-03 | Activation fail-closed scenarios show blocked/unavailable — not silent zero success |
| FR-FUP-01 | Promise/closure states do not silently alter posted payments |

### 4.3 Expenses & recurring

| Check ID | Rule |
| --- | --- |
| FR-EXP-01 | Draft → approve → pay posts payment once |
| FR-EXP-02 | Reverse adjusts activity by reversed_at rules |
| FR-REC-01 | Generate creates occurrences/drafts per series; **no auto-pay** |

### 4.4 Faculty compensation

| Check ID | Rule |
| --- | --- |
| FR-FC-01 | Entitlement calculation matches agreement type (fixed / percent) per P019 |
| FR-FC-02 | Payout posts once; reverse audited |
| FR-FC-03 | Faculty metrics excluded from “profit” claims |

### 4.5 Unified finance

| Check ID | Rule |
| --- | --- |
| FR-UF-01 | UF-STU-VALID matches sum of valid student POSTED in period |
| FR-UF-02 | UF-*-REV uses reversal timestamp basis (IST) per activity spec |
| FR-UF-03 | UF-*-NET = gross − rev (may be negative) |
| FR-UF-04 | UF-OUT-VALID / UF-DIFF-CO only when scope compatibility passes; else unavailable |
| FR-UF-05 | UF-DIFF-RP not required; deferred — do not FAIL |
| FR-UF-06 | Unavailable centre-sliced student figures ≠ display as 0 |
| FR-UF-07 | Report totals computed before pagination |

---

## 5. Sampling method for BA

1. Re-seed disposable DB.  
2. Execute a fixed script of create/pay/reverse actions from UAT-E2E scenarios.  
3. Export/observe UI totals for the same IST period.  
4. Compare to ORM aggregates via Django shell **under `config.settings.uat` only** (or recorded admin reports).  
5. Attach worksheet to `docs/verification/p022-ba/` (future).

Tolerance: **exact Decimal match** to 0.01 INR; no float.

---

## 6. Explicit non-goals

| Non-goal | Reason |
| --- | --- |
| Bank statement match | Not in R1 |
| GST tax invoice | B11 deferred |
| P&L / profit | Not authorized labeling |
| Payroll / GL | Deferred |
| Production MOT register continuity | PB-08 |
| Neon concurrency proof | PB-01 / F-PG-01 |

---

## 7. Failure handling

Reconciliation mismatch on in-scope metrics → defect severity **Critical** or **High** per [Defect Process](P022_UAT_DEFECT_MANAGEMENT_PROCESS.md). Retest after fix with clean seed.

---

## 8. Hard statements

**FINANCIAL RECONCILIATION NOT EXECUTED IN P022-A.**  
**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**
