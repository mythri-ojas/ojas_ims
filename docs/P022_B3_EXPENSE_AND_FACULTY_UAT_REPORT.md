# P022-B3 Expense and Faculty Compensation UAT Report

**Status:** TECHNICAL EXECUTION COMPLETE — PENDING HUMAN REVIEW  
**Baseline:** `100be4b1500a84b49718ddefc77356f2f1371f14`  
**Decisions:** D-P022-07 / C115 accept EF01–EF50 as UAT controls. They do not replace EX01–EX22, C59, C68, or approved P018/P019 financial rules.  
**Production:** NOT AUTHORIZED

## Scope

Isolated technical UAT of expense categories, Centre authorization, expense creation and submission, private attachments, approval and rejection, vendor settlement, employee reimbursement, retrospective recognition, payment reversal, recurring expenses, faculty compensation, reports, dashboards, and financial reconciliation.

## EF01–EF50

| ID | Control | Technical result |
| --- | --- | --- |
| EF01 | Isolated synthetic data | PASS |
| EF02 | Category lifecycle | PASS |
| EF03 | Unique expense identifiers | PASS |
| EF04 | Mandatory expense Centre | PASS |
| EF05 | Independent Centre authorization | PASS |
| EF06 | Approved creation validation | PASS |
| EF07 | Draft editing lifecycle | PASS |
| EF08 | Submission evidence or reason | PASS |
| EF09 | Private attachments | PASS |
| EF10 | Mandatory approval | PASS |
| EF11 | Creator cannot approve own expense | PASS |
| EF12 | Submitter cannot approve own expense | PASS |
| EF13 | Rejection preserves history | PASS |
| EF14 | Withdrawal rules | PASS |
| EF15 | Approved terms not rewritten | PASS |
| EF16 | Vendor obligations separate from settlements | PASS |
| EF17 | Employee reimbursement separate | PASS |
| EF18 | Retrospective payments are not duplicate expenditure | PASS |
| EF19 | Decimal payment amounts | PASS |
| EF20 | Expense overpayment rejected | PASS |
| EF21 | Modes and references validated | PASS |
| EF22 | Unique expense payment identifiers | PASS |
| EF23 | Payment retries idempotent | PASS |
| EF24 | Payment reversals preserve history | PASS |
| EF25 | Reversal is not a refund | PASS |
| EF26 | Expense payable balances reconcile | PASS |
| EF27 | Pending approval is not an approved obligation | PASS |
| EF28 | Recurring templates are not liabilities | PASS |
| EF29 | Recurring periods uniquely identifiable | PASS |
| EF30 | Duplicate generation prevented | PASS |
| EF31 | Calendar anchor behavior | PASS |
| EF32 | Pause, resume, and skip preserve history | PASS |
| EF33 | Generated expenses require normal approval | PASS |
| EF34 | Recurring estimates separate from payments | PASS |
| EF35 | Faculty compensation independent of expenses | PASS |
| EF36 | Fixed compensation basis | PASS |
| EF37 | Percentage compensation basis | PASS |
| EF38 | Batch agreement terms preserved | PASS |
| EF39 | Entitlement lifecycle | PASS |
| EF40 | Independent entitlement approval | PASS |
| EF41 | Faculty payout overpayment rejected | PASS |
| EF42 | Unique faculty payout identifiers | PASS |
| EF43 | Faculty payout reversals preserve history | PASS |
| EF44 | Faculty outstanding balances reconcile | PASS |
| EF45 | Report date bases | PASS |
| EF46 | Current balances independent of activity filters | PASS |
| EF47 | Unauthorized actions cause no mutation | PASS |
| EF48 | Integrity anomalies fail safely | PASS |
| EF49 | Existing Centre attribution limitations preserved | PASS |
| EF50 | Human business sign-off remains pending | PASS |

## Results

Authoritative catalogue scenarios: **120 PASS**. Letter overlays: **41 PASS**, non-additive. Financial variance: **0.00**. EX20 separation preserved.

Evidence: `docs/verification/p022-b3/scenario-results.json`.
