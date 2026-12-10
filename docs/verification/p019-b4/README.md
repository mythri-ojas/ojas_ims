# P019-B4 — Faculty Compensation Payouts

**Task:** OjasIMS-R1-P019-B4 / B4A  
**Result:** **ACCEPTED**  
**Decisions:** **C75** (implementation), **C76** (acceptance)
**Consolidated pack:** `docs/verification/p019-b4a/`

## Checkpoint

| Item | Actual |
| --- | --- |
| Parent | P019-B3A `064ca57` |
| Commit | `d7b5e648eb46a7467e538c06d80c62cc62cb95ff` |
| Schema | `finance.0022_faculty_compensation_payout_foundation` |
| Baseline suite (B3A) | **898** |
| Current suite | **907 passed** |
| Delta | **+9** |
| Browser | 14 × 7 = **98**, overflow **0**, console **0** |
| Matrix | **200 / 200 PASS** |
| E2E A–T | **20 / 20 PASS** |

## Implementation verified

- `FacultyCompensationPayout` + `FacultyCompensationPayoutSequence`
- `FCPAY-YYYY-####`
- Record: Director / Admin / FINANCE
- Reverse: Director only (mandatory reason; number/amount/date/mode/reference preserved)
- Full and partial settlement; overpayment blocked
- Cash / UPI / Bank / Card; mandatory non-cash reference
- Derived UNPAID / PARTIALLY_PAID / FULLY_PAID
- Cancellation blocked when POSTED payouts exist
- EX20 preserved (no Expense / ExpensePayment / student Payment)
- Optional proofs deferred (D-P019-08)

## Gates

| Gate | Result |
| --- | --- |
| FCPAY numbering | PASS |
| Full/partial settlement | PASS |
| Overpayment blocked | PASS |
| Director reversal | PASS |
| EX20 separation | PASS |
| Cancel blocked with POSTED payouts | PASS |
| Centre isolation | PASS |
| Fresh + upgrade migration 0022 | PASS |
| ORM registers constant through N=1000 | PASS |
| Browser 98/0/0 | PASS |
| Django check / no drift | PASS |

## Stop

**P019-B5 not started.** Not pushed. Production deployment **NOT AUTHORIZED**.
