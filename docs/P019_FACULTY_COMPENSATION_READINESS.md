# P019 Faculty Compensation — Readiness Note

**Updated:** P019-A / **C68** architecture complete. **No P019-B1 implementation.**

## Boundaries (EX20 / FC01)

Faculty compensation must remain separate from ordinary Expense Management. Do not post faculty payouts as `Expense` / `ExpensePayment`.

## Architecture status

| Item | Status |
| --- | --- |
| FC01–FC22 | Recorded under **C68** |
| Specs | `FACULTY_COMPENSATION_SPECIFICATION.md` + data model / security / plan |
| Evidence | `docs/verification/p019-a/` |
| Schema | None (still `finance.0018`) |
| Next | **P019-B1** agreement master — not started |

## Existing assets to reuse carefully

- Faculty Master (`apps.faculty`) and Batch faculty associations
- Admission / student collection services (`apps.finance.services`) — student cash only; percent bases **read** `Payment.batch_at_payment`
- Centre authorization (`apps.core` CF helpers)
- Payment / reverse patterns from expense payments — pattern reference only; separate domain models
- Reporting/dashboard helpers — must not double-count faculty with expense outflows or student collections (P020 risk)

## Duplicate-count risks for P019/P020

1. Faculty payout posted both as Expense and FacultyCompensation.
2. Dashboard “expense payments” including faculty without separate series.
3. Recurring templates used for salary without P019 lifecycle.

## Next step

Await explicit **P019-B1** authorization before models, migrations, or calculations.
