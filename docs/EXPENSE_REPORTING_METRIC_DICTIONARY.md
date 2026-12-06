# Expense Reporting Metric Dictionary (P018-B6 / C63)

All monetary values use `Decimal` quantized to 0.01. Centre scope applied before aggregation.

| Metric ID | Label | Source | Eligible states | Classification | Date basis | Formula | Exclusions | Drill-down |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OBL-APPROVED-AMT | Approved expense amount | Expense | APPROVED | All in filter | Current (optional expense_date cohort) | Σ amount | Draft/pending/rejected/cancelled | Register `status=APPROVED` |
| OBL-VENDOR-PAY | Vendor payables | Expense | APPROVED | ORG_OBLIGATION | Current | Σ (amount − valid POSTED) | Reimbursement/retrospective | Unpaid/partial vendor |
| OBL-REIMB-PAY | Reimbursement payables | Expense | APPROVED | EMPLOYEE_FUNDED | Current | Σ (amount − valid POSTED) | Vendor obligations | Reimbursement filter |
| OBL-COMBINED | Combined current payable | derived | — | Vendor + reimb | Current | Vendor + reimb | — | — |
| PAY-VALID | Valid recorded payments | ExpensePayment | POSTED | All kinds in scope | payment_date in period | Σ amount | REVERSED | Payment mode / register |
| PAY-GROSS | Gross originally recorded | ExpensePayment | POSTED or REVERSED | — | payment_date in period | Σ amount | — | — |
| PAY-REV-ADJ | Reversal adjustments | ExpensePayment | REVERSED | — | reversed_at date in period | Σ amount | Not a refund | Reversal register |
| PAY-NET | Net adjusted movement | derived | — | — | Mixed bases labelled | Gross − reversals | — | — |
| OPS-PENDING | Pending approval | Expense | PENDING_APPROVAL | — | Current | count / Σ amount | — | Pending list |
| OPS-RETRO-PEND | Retrospective recognition pending | Expense | APPROVED | ORG_ALREADY_PAID | Current | count with paid=0 | — | Retrospective filter |
| CAT-* | Category obligations | Expense | APPROVED | Snapshots | Current | group by category_name_snapshot | Recurring estimates | Category filter |
| CTR-* | Centre summary | Expense + Payment | scoped | Snapshots | Mixed labelled | per centre_id | Unauthorized centres | — |
| MODE-* | Payment mode | ExpensePayment | POSTED | — | payment_date | group by mode | Whole-expense allocation | Mode EXISTS filter |
| REC-EST | Active fixed expected sum | RecurringExpense | ACTIVE FIXED | Estimate | n/a | Σ expected_amount | **Excluded from OBL/PAY** | Recurring register |

**Join rule:** Never SUM expense.amount across JOINed payments/attachments/history. Use subqueries or separate aggregates.

**Historical as-of payable:** Not implemented (ER17).

**Dashboard reuse (P018-B7 / C65):** Operations Dashboard cards consume the same helpers (`current_approved_obligations`, `payment_activity_for_period`, `operational_counts`, `category_obligation_report`, `monthly_analysis`, `recurring_expense_report`) via `apps/finance/expense_dashboard.py`. No dashboard-specific financial reinterpretation.
