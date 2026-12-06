# Unified Finance — Data Source Inventory (P020-A / C82)

**Status:** Architecture accepted with P020-A. No application changes in this phase.  
**Parent baseline:** P019-BA `757d76715eb2ac6856457e7c38f7fb4674d5ab15` · freeze `finance.0022`.

Authoritative financial sources inspected from `apps/finance/models.py` and related reporting helpers. Do not invent alternate transaction models in P020.

---

## 1. Student collections and dues

| Source | App / Model | PK / Identifier | Amount fields | Lifecycle | Business dates | Recording / reverse | Centre attribution | Authoritative service / helpers | Permissions | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Student payment | `finance.Payment` | `id` / `payment_number` | `amount` | `POSTED`, `REVERSED` | `payment_date` | `created_at`; `reversed_at`, `reversed_by`, `reversal_reason` | **No Centre FK.** Optional `batch_at_payment` (nullable historical attribution) | Payment recording / reverse services; dashboard collections helpers | `can_view_payment_details`, collect roles Admin/Director/Finance | Receipt is documentary evidence — **do not sum Receipt + Payment**. Legacy Centre ownership **must not be inferred** (FI17) |
| Official receipt | `finance.Receipt` | `id` / receipt number | amount snapshot of linked payment | ISSUED / VOID lifecycle | receipt/issue dates | MOT gated | `centre_name_snapshot` on receipt (documentary), not student Payment Centre ownership | Receipt issuance / void services | Finance view + MOT gates | Not a second collection transaction |
| Fee change | `finance.FeeChangeRequest` | `id` | requested/approved fee deltas | approval workflow | request/approval timestamps | — | Via admission context only | Fee change services | Fee change view/approve | Affects receivable calculation; not cash movement |
| Fee schedule | `finance.FeeSchedule` | `id` | schedule totals via installments | DRAFT / ACTIVE / superseded patterns | schedule dates | review events | Via admission/batch — **no reliable Payment.centre** | Fee schedule services | Fee dues / schedule roles | Operational ACTIVE activation still production-blocked |
| Fee installment | `finance.FeeInstallment` | `id` | installment `amount`, due date | schedule child | `due_date` | — | Same as schedule | Fee dues portfolio helpers | Fee dues viewers | Confirmed overdue ≠ full outstanding |
| Payment allocation | `finance.PaymentAllocation` | `id` | allocated amount | linked to Payment + installment | allocation timing | — | Via payment | Allocation services | Payment viewers | Do not double-count with Payment.amount |
| Fee follow-up | `finance.FeeFollowUp` + related history/promise/closure/reopen models | follow-up number | promise amounts (operational) | OPEN / closed / review states | due / interaction dates | change events | Via admission | Follow-up services | Follow-up viewers/managers | Action counts, not cash collections |

**Student outstanding (receivables):** computed from eligible admissions / agreed fees − valid POSTED payments (with fee-change, cancellation, schedule-review, unscheduled rules from P015–P017). Not a stored ledger balance table.

---

## 2. Ordinary expense domain

| Source | App / Model | PK / Identifier | Amount fields | Lifecycle | Business dates | Recording / reverse | Centre attribution | Authoritative helpers | Permissions | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Expense obligation | `finance.Expense` | `id` / expense number | `amount` | DRAFT, PENDING_APPROVAL, APPROVED, REJECTED, CANCELLED (+ retrospective classifications) | `expense_date`, invoice date fields, `approved_at` | `created_at` | `centre` FK + code/name snapshots | `expense_reports.py`, `expense_dashboard.py` | `can_view_expenses` + Centre scope | Approved ≠ paid (FI05). Pending ≠ obligation (FI08) |
| Expense payment | `finance.ExpensePayment` | `id` / payment number | `amount` | `POSTED`, `REVERSED` | `payment_date` | `created_at`; `reversed_at` + reason | Centre snapshots on payment | Expense payment services + reporting | Expense payment roles + Centre | Never faculty compensation (EX20) |
| Expense approval history | `finance.ExpenseApprovalHistory` | `id` | — | audit trail | timestamps | — | snapshots | — | viewers | Not an additional obligation (FI / EX20 family) |
| Recurring template | `finance.RecurringExpense` | `id` / number | `expected_amount` | ACTIVE / paused / closed | schedule metadata | change history | `centre` FK + snapshots | Recurring helpers | Expense manage/view | **Planning estimate only** (FI09) — excluded from OBL/PAY |
| Recurring occurrence | `finance.RecurringExpenseOccurrence` | `id` | expected | due / generated / overdue | occurrence due date | — | via template centre | Recurring report | Expense viewers | Not a payment; generated Expense enters normal workflow |

Metric dictionary: `docs/EXPENSE_REPORTING_METRIC_DICTIONARY.md` (P018 / C63).

---

## 3. Faculty compensation domain (EX20)

| Source | App / Model | PK / Identifier | Amount fields | Lifecycle | Business dates | Recording / reverse | Centre attribution | Authoritative helpers | Permissions | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Agreement / config | `FacultyCompensationAgreement` (+ config models where present) | agreement number | rate/config | ACTIVE/INACTIVE patterns | effective dates | change history | `centre` FK + snapshots | Agreement services | FC manage/view | Config alone ≠ approved obligation (FI05) |
| Entitlement | `FacultyCompensationEntitlement` | entitlement number | `calculated_amount` | pending / approved / rejected / cancelled | period bounds, `approved_at` | approval history | `centre` FK + snapshots | `faculty_compensation_reports.py` | FC view + Centre | Pending excluded from obligations |
| Payout | `FacultyCompensationPayout` | FCPAY number | `amount` | `POSTED`, `REVERSED` | `payment_date` | `created_at`; `reversed_at` | `centre` FK + snapshots | Payout services + reports/dashboard | FC payout roles + Centre | Separate from `ExpensePayment` |
| Approval history | `FacultyCompensationApprovalHistory` | `id` | — | audit | timestamps | — | snapshots | — | viewers | Not a second obligation |

Metric dictionary: `docs/FACULTY_COMPENSATION_REPORTING_METRIC_DICTIONARY.md` (P019).

---

## 4. Cross-cutting reporting / dashboard helpers (reuse — do not duplicate formulas)

| Helper module | Domain | Notes |
| --- | --- | --- |
| Fee dues / collections dashboard helpers (core/finance) | Student | Period collections; dues buckets |
| `apps/finance/expense_reports.py` / `expense_dashboard.py` | Ordinary expense | OBL/PAY/OPS metrics |
| `apps/finance/faculty_compensation_reports.py` / `faculty_compensation_dashboard.py` | Faculty | Obligation / payout / outstanding |
| Proposed `apps/finance/unified_financial_reporting.py` | Unified read-only | **P020-B1+ only** — orchestrates domain helpers |

---

## 5. Explicit non-sources for P020 money totals

- Receipt amounts summed in addition to Payment amounts  
- Recurring expected amounts as expenditure  
- Pending approvals as obligations  
- Agreement/config rows as entitlements  
- Approval-history rows as obligations or payouts  
- Bank statements / GL postings (out of scope)  
- Inferred Centre on legacy student Payment rows  

---

## 6. Inventory acceptance

| Gate | Result |
| --- | --- |
| Models inspected from repository | Pass |
| EX20 separation documented | Pass |
| Legacy student Centre gap documented | Pass |
| Duplicate transaction tables proposed | **No** |
