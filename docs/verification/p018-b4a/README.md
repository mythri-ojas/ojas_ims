# P018-B4A — Expense Payments Acceptance Checkpoint

**Result:** **ACCEPTED** — **P018-B4 COMPLETE**
**Decisions:** **C59** (auto-accept), **C60** (acceptance)
**Migration:** `finance.0017_expense_payment_foundation`

## Previous checkpoint
| Item | Actual |
| --- | --- |
| Parent | `48f96a0` P018-B3 |
| B3 regression | **794** |

## Decisions (C59)
D-P018-07 EXPPAY sequence; D-P018-15 retrospective ORG_ALREADY_PAID; D-P018-16 EMPLOYEE_FUNDED reimbursement; D-P018-17 advance deferred; D-P018-18 cancel blocked when POSTED payments; D-P018-22 non-cash ref; D-P018-23 Director full reverse; D-P018-26 no future payment_date.

## Schema
`ExpensePaymentSequence`, `ExpensePayment`, `ExpenseAttachment.expense_payment` optional FK.

## Formulas (APPROVED)
valid_paid = Σ POSTED; outstanding = approved − valid_paid; UNPAID / PARTIALLY_PAID / FULLY_PAID derived (not stored).

## EX07
ORG_ALREADY_PAID: retrospective payment after approval with proof; no double settlement. EMPLOYEE_FUNDED: reimbursement kind only (personal spend ≠ org outflow). Advances deferred.

## Acceptance
| Metric | Count |
| --- | ---: |
| Matrix B4-### | **200 PASS** |
| Full suite | **814 / 814** |
| Browser | **112 / 0 overflow / 0 console** |

## STOP
No P018-B5. No push/merge/deploy. Durable object storage still production blocker.
