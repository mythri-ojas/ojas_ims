# Faculty Payment Specification (P019-B4)

**Status:** **ACCEPTED (C75–C76)** with B4A.  
**Parent:** `docs/FACULTY_COMPENSATION_SPECIFICATION.md` (C68).  
**Schema:** `finance.0022_faculty_compensation_payout_foundation`.

## Purpose

Record audited cash/bank settlements against **approved** faculty compensation entitlements. Separate from Expense / ExpensePayment / student Payment (EX20 / FC01).

## Numbering

`FCPAY-YYYY-####` via `FacultyCompensationPayoutSequence` (Asia/Kolkata year; atomic; padding ≥ 4).

## Eligibility

Only `APPROVED` entitlements. Reject draft/pending/rejected/cancelled. Overpayment blocked. Amount ≥ ₹0.01, 2 dp.

## Outstanding

`Valid Paid` = sum POSTED payouts.  
`Outstanding` = approved `calculated_amount` − Valid Paid.  
Statuses: `UNPAID` / `PARTIALLY_PAID` / `FULLY_PAID` (derived).

## Modes

Cash, UPI, Bank Transfer, Card. Non-cash requires transaction reference.

## Dates

`payment_date` ≤ Asia/Kolkata today. Backdate requires reason and Director/Admin (D-P019-17).

## Permissions

| Action | Dir | Admin | Manager | FINANCE |
| --- | --- | --- | --- | --- |
| View | Yes | Yes | Yes | Yes |
| Record | Yes | Yes | No | Yes |
| Reverse | Yes | No | No | No |

Centre-scoped. Counsellor denied.

## Reversal

Director-only, full reverse, mandatory reason. Preserves number/amount/date/mode. Not a cash recovery.

## Lifecycle

Cancel APPROVED blocked while POSTED payouts exist (D-P019-18). Approved amount immutable on payout.

## Proofs

Optional payout proofs deferred (D-P019-08); durable object storage remains production blocker.

## Reporting

P019-B5/B5A (C77–C78) adds read-only registers/reports. See `FACULTY_COMPENSATION_REPORTING_SPECIFICATION.md`.

## Out of scope

Payroll, TDS, bank transfer execution, P019-B6 dashboard strip, P020.
