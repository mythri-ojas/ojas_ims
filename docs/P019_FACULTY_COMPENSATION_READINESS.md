# P019 Faculty Compensation — Readiness Note

**Updated:** P019-B4/B4A / **C75–C76** payouts accepted. **P019-B5 not started.**

## Boundaries (EX20 / FC01)

Faculty compensation remains separate from ordinary Expense Management. Do not post faculty payouts as `Expense` / `ExpensePayment`.

## Status

| Item | Status |
| --- | --- |
| Architecture C68 | Complete |
| Configuration master B1 | **Accepted** (`finance.0019`) |
| Entitlements B2 | **Accepted** (`finance.0020`) |
| Approval B3 | **Accepted** (`finance.0021`) |
| Payouts B4 | **Accepted** (`finance.0022`) |
| Reports B5 | Not started |

## B5 integration contract

- Read approved entitlements + POSTED/REVERSED payouts for obligation vs settlement reports.
- Label batch contribution **not net profit** (FC16 / D-P019-12).
- Do not merge faculty payouts into Expense Overview totals.

## Next step

Await explicit **P019-B5** authorization before compensation reports.
