# Unified Finance Balance Specification — P020-B3

**Status:** Development accepted (C88–C89)  
**Module:** `apps/finance/unified_financial_balances.py`  
**Registry:** `apps/finance/unified_financial_reporting.py`  
**Schema:** No migration (baseline remains `finance.0022`)

## Scope

Current (as-of Asia/Kolkata business date) receivables and payables integration on the accepted unified reporting foundation. No UI, no UF-DIFF-RP, no historical as-of, no student Centre backfill.

## Metric catalogue

| ID | Meaning | Source |
| --- | --- | --- |
| UF-STU-RECV | Current student fee receivables | Pending fee outstanding (P015–P017) |
| UF-STU-PEND-ADM | Pending fee admission count | Positive outstanding admissions |
| UF-STU-OD | Confirmed overdue | P017 portfolio |
| UF-STU-DUE-TODAY | Confirmed due today | P017 portfolio |
| UF-STU-UPCOMING | Upcoming scheduled | P017 portfolio (all future, not a limited window alone) |
| UF-STU-UNSCHED | Unscheduled outstanding | P017 portfolio |
| UF-STU-REVIEW | Schedule review required outstanding | P017 portfolio |
| UF-EXP-VENDOR | Current vendor payables | P018 `current_approved_obligations` |
| UF-EXP-REIMB | Current employee reimbursement payables | P018 |
| UF-EXP-PEND | Pending expense approval | Operational counts (excluded from payables) |
| UF-EXP-RETRO | Retrospective recognition pending | ORG_ALREADY_PAID unpaid (excluded from ordinary payables) |
| UF-FC-PAY | Current faculty compensation payables | P019 obligations |
| UF-FC-PEND | Pending entitlement approval | Excluded from payables |
| UF-FC-UNPAID | Unpaid entitlement count | Derived |
| UF-FC-PARTIAL | Partially paid entitlement count | Derived |
| UF-PAY-TOTAL | Vendor + reimb + faculty when scopes compatible | Requires expense + faculty permissions |

**Deferred:** UF-DIFF-RP (unchanged).

## Date contract

Balance metrics use `date_ctx.as_of` (IST business today). They ignore selected historical activity period filters (`period_start` / `period_end` are null on balance envelopes). Activity metrics remain period-bound (B2).

## Reconciliation

Student receivables: `UF-STU-RECV` equals the sum of OD + due-today + upcoming + unscheduled + review-required outstanding. Failure → `INTEGRITY_ERROR` without fabricated residual.

UF-PAY-TOTAL: all three components must be `AVAILABLE`; otherwise restricted/unavailable with no partial sum.

## Centre / FI17

Student balances remain `LEGACY_STUDENT_UNSCOPED`. No inferred Centre ownership. Expense and faculty remain Centre-scoped. C83 / C85 / C87 preserved.

## Read-only

Reporting never mutates admissions, payments, expenses, entitlements, payouts, schedules, Centres, or memberships.

## Verification

See `docs/verification/p020-b3/` and `docs/verification/p020-b3a/`.
