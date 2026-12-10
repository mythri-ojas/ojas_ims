# Unified Financial Metric Dictionary (P020-A / C82)

**Status:** Architecture accepted (C82–C83). **P020-B1…B4** implemented (C84–C91): foundation, activity, balances, Centre-wise reporting. UF-DIFF-RP remains deferred. Centre-sliced student metrics unavailable (FI17).
**Reuse:** P015–P017 student finance, P018 expense dictionary, P019 faculty dictionary.
**Money type:** `Decimal` quantized to 0.01 (FI13). **Timezone / FY:** Asia/Kolkata; FY 1 Apr–31 Mar (FI14–FI15).
**Reporting posture:** Read-only (FI20). Unauthorized / unavailable ≠ zero (FI18).

Metric families (do not combine without an explicit compatible definition):

| Family | Code | Meaning |
| --- | --- | --- |
| A | Period financial activity | Movement in a reporting period |
| B | Current financial balances | As-of stock (current IST business date) |
| C | Approval workflow activity | Pipeline; not obligations |
| D | Reversal adjustments | Adjustment activity on reverse date |
| E | Operational planning estimates | Recurring / forecasts |
| F | Financial action counts | Operational work items |
| G | Data quality / unavailable | Scope gaps, anomalies |

---

## Student collections (A / B / D)

| ID | Display name | Family | Purpose | Source / service | Included | Excluded | Formula | Date basis | Centre | Permissions | Reversal | Drill-down | Zero vs unavailable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UF-STU-GROSS | Gross Original Recorded Student Collections | A | Original recorded collections in period | `Payment` | Rows with `payment_date` in period (POSTED or later REVERSED) | Receipts; non-payment rows | Σ `amount` | `payment_date` | **Legacy: unreliable** — Centre-combined metrics unavailable for scoped users (FI17) | `can_view_payment_details` | Later reverse still in gross of original month | Payment register | Unauthorized → unavailable |
| UF-STU-VALID | Valid POSTED Student Collections | A | Currently valid collections in period | `Payment` POSTED | POSTED + `payment_date` in period | REVERSED; Receipts | Σ `amount` | `payment_date` | Same legacy rule | Payment view | Excluded from valid | Payment register | Unauthorized → unavailable |
| UF-STU-REV | Student Payment Reversal Adjustments | D | Reversal adjustments in period | `Payment` REVERSED | REVERSED + `reversed_at` IST date in period | POSTED | Σ `amount` | `reversed_at` IST date | Same | Payment view | **Not cash refund** (FI06) | Reversal register | Unauthorized → unavailable |
| UF-STU-NET | Net Adjusted Recorded Student Collection Movement | A/D | Gross − reverse adj. for period | derived | — | — | Gross − UF-STU-REV | Mixed labelled | Same | Payment view | Do not subtract twice | Overview | Unavailable if either component unavailable |
| UF-STU-RECV | Current Student Fee Receivables | B | Current outstanding fees | Fee dues portfolio (P015–P017) | Eligible admissions; valid deductions | Cancelled ineligible; pending fee admissions as cash | Authoritative outstanding calc | **Current** as-of IST | Legacy Centre gap | `can_view_fee_dues` / payment view as today | Reverse increases receivable | Fee dues | Unauthorized → unavailable |
| UF-STU-PEND-ADM | Pending Fee Admission Count | F/C | Admissions awaiting fee confirmation | Admission / fee workflow | Pending fee states | Confirmed | Count | Current | Legacy | Fee/admission viewers | N/A | Pending list | Hide if unauthorized |
| UF-STU-OD | Confirmed Overdue Fees | F/B | Confirmed overdue bucket | Fee dues | Confirmed overdue rules | Full outstanding as overdue | Count / amount per P017 | Current | Legacy | Fee dues | N/A | Overdue register | Unauthorized → unavailable |
| UF-STU-DUE-TODAY | Confirmed Due Today Fees | F/B | Due today bucket | Fee dues | Confirmed due today | Overdue/upcoming mix-ups | Count / amount | Current IST date | Legacy | Fee dues | N/A | Due today | Unauthorized → unavailable |
| UF-STU-UPCOMING | Upcoming Scheduled Dues | F/B | Future scheduled dues | Fee dues | Upcoming per schedule | Unscheduled | Count / amount | Current | Legacy | Fee dues | N/A | Upcoming | Unauthorized → unavailable |
| UF-STU-UNSCHED | Unscheduled Outstanding | F/B | Outstanding without schedule | Fee dues | Unscheduled rules | Scheduled | Count / amount | Current | Legacy | Fee dues | N/A | Unscheduled | Unauthorized → unavailable |
| UF-STU-REVIEW | Schedule Review Required Outstanding | F/B | Review-required outstanding | Fee dues / review events | Review required | Normal scheduled | Count / amount | Current | Legacy | Fee dues | N/A | Review list | Unauthorized → unavailable |

**Rules:** Do not use receipt count as payment count. Do not sum Receipt amounts in addition to Payment amounts.

---

## Ordinary expense (A / B / C / D / E)

| ID | Display name | Family | Source | Included | Excluded | Formula | Date basis | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UF-EXP-OBL | Current Approved Ordinary Expense Obligations | B | `Expense` APPROVED | Approved | Draft/pending/rejected/cancelled; faculty | Σ amount | Current | Not cash (FI05) |
| UF-EXP-ACT | Approved Expense Activity | A | `Expense` APPROVED | `approved_at` in period | Non-approved | Σ amount | Approval date IST | Activity ≠ payable stock |
| UF-EXP-VALID | Valid Recorded Expense Payments | A | `ExpensePayment` POSTED | POSTED + `payment_date` in period | REVERSED; faculty payouts | Σ amount | `payment_date` | Centre-scoped |
| UF-EXP-GROSS | Gross Original Recorded Expense Payments | A | ExpensePayment | payment_date in period | Faculty | Σ amount | `payment_date` | Includes later-reversed |
| UF-EXP-REV | Expense Payment Reversal Adjustments | D | REVERSED | `reversed_at` IST in period | POSTED | Σ amount | Reverse date | Not cash recovery |
| UF-EXP-NET | Net Adjusted Recorded Expense Movement | A/D | derived | — | — | Gross − REV | Mixed labelled | No double subtract |
| UF-EXP-VENDOR | Current Vendor Payables | B | Expense APPROVED ORG_OBLIGATION | Outstanding > 0 | Reimb/retro pending as vendor | amount − valid POSTED | Current | P018 OBL-VENDOR-PAY |
| UF-EXP-REIMB | Current Employee Reimbursement Payables | B | APPROVED EMPLOYEE_FUNDED | Outstanding > 0 | Vendor | amount − valid POSTED | Current | FI11 |
| UF-EXP-RETRO | Retrospective Recognition Pending | G/C | APPROVED ORG_ALREADY_PAID unpaid | Retro pending | New vendor payables | Count / amount | Current | FI10 — not second cash outflow |
| UF-EXP-PEND | Pending Expense Approval Amount | C | PENDING_APPROVAL | Pending | Approved | Σ amount | Current | FI08 |
| UF-EXP-REC | Recurring Expense Planning Estimates | E | RecurringExpense ACTIVE FIXED | Expected | Actual Expense/Payment | Σ expected | n/a | FI09 |

Preserve P018 dictionary IDs as authoritative domain definitions; UF-* are unified aliases for orchestration.

---

## Faculty compensation (A / B / C / D)

| ID | Display name | Family | Source | Included | Excluded | Formula | Date basis | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UF-FC-OBL | Current Approved Faculty Compensation Obligations | B | Entitlement APPROVED | Approved | Config/agreement alone; pending | Σ calculated_amount | Current | EX20 |
| UF-FC-ACT | Approved Faculty Compensation Activity | A | Entitlement APPROVED | `approved_at` in period | Non-approved | Σ calculated_amount | Approval date | |
| UF-FC-VALID | Valid Faculty Payouts | A | `FacultyCompensationPayout` POSTED | POSTED + payment_date in period | REVERSED; ExpensePayment | Σ amount | `payment_date` | FI03 |
| UF-FC-GROSS | Gross Original Recorded Faculty Payouts | A | Payouts | payment_date in period | ExpensePayment | Σ amount | `payment_date` | |
| UF-FC-REV | Faculty Payout Reversal Adjustments | D | REVERSED | reversed_at IST in period | POSTED | Σ amount | Reverse date | Not refund |
| UF-FC-NET | Net Adjusted Recorded Faculty Payout Movement | A/D | derived | — | — | Gross − REV | Mixed labelled | |
| UF-FC-PAY | Current Faculty Compensation Payables | B | Approved − valid POSTED | Outstanding > 0 | Pending | Outstanding | Current | |
| UF-FC-PEND | Pending Entitlement Approval Amount | C | PENDING_APPROVAL | Pending | Approved | Σ calculated_amount | Current | FI08 |
| UF-FC-UNPAID | Unpaid Entitlement Count | F | APPROVED unpaid | Unpaid | Partial/paid | Count | Current | |
| UF-FC-PARTIAL | Partially Paid Entitlement Count | F | APPROVED partial | Partial | Unpaid/paid | Count | Current | |

---

## Unified outflow and difference metrics

| ID | Display name | Family | Formula | Availability rule |
| --- | --- | --- | --- | --- |
| UF-OUT-VALID | Total Valid Recorded Outflows | A | UF-EXP-VALID + UF-FC-VALID | Only if same period, payment_date basis, authorized Centre population comparable, currency INR, EX20 intact. Else **unavailable** (not zero). |
| UF-DIFF-CO | Recorded Collection–Outflow Difference | A | UF-STU-VALID − UF-OUT-VALID | Requires compatible scopes for student + expense + faculty. **Not** net profit / bank / cash / taxable income (FI21–FI22). Else unavailable. |
| UF-OUT-NET | Unified Net Adjusted Recorded Outflow Movement | A/D | UF-EXP-NET + UF-FC-NET | Same compatibility; sign: outflows positive as expenditure movement |
| UF-DIFF-NET | Unified Net Adjusted Collection–Outflow Difference | A/D | UF-STU-NET − UF-EXP-NET − UF-FC-NET | Compatible scopes only; do not subtract reversals twice |
| UF-PAY-TOTAL | Total Current Payables | B | UF-EXP-VENDOR + UF-EXP-REIMB + UF-FC-PAY | Compatible Centre scopes; exclude pending/retro/recurring estimates |
| UF-DIFF-RP | Recorded Receivable–Payable Difference | B | UF-STU-RECV − UF-PAY-TOTAL | **Deferred by default (FI12 / management risk).** If enabled later: label exactly; never “working capital / liquidity / profit”. Prefer unavailable when student Centre scope incompatible |

---

## Action counts (F) — never sum into one misleading total

Student fee follow-ups due; confirmed overdue admissions; schedule review required; pending follow-up closures; pending reopen reviews; pending expense approvals; vendor payables count; employee reimbursement payables count; retro recognition pending; recurring due/overdue; pending FC entitlement approvals; unpaid FC entitlements; partially paid FC entitlements.

Each links to its authoritative destination.

---

## Anomaly / unavailable (G)

| Condition | Behavior |
| --- | --- |
| Unauthorized module or Centre | Metric unavailable / hidden — **not zero** |
| Negative outstanding / overpaid | Surface anomaly; do not silent clamp |
| Missing historical Centre attribution (student) | Combined Centre metrics unavailable |
| Unreconciled aggregate vs drill-down population | Fail closed — do not publish total |
| Duplicate join risk | Use separate domain aggregates / grouped subqueries — not SUM DISTINCT money |

---

## Synthetic reconciliation expectations (architecture only)

See `docs/UNIFIED_FINANCE_INTEGRATION_SPECIFICATION.md` § Reconciliation. Not live DB results.
