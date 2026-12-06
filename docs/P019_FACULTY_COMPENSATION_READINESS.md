# P019 Faculty Compensation — Readiness Note (read-only)

Prepared during P018-BA. **No P019 implementation.**

## Boundaries (EX20)

Faculty compensation must remain separate from ordinary Expense Management. Do not post faculty payouts as `Expense` / `ExpensePayment` without an explicit P019 architecture decision.

## Existing assets to reuse carefully

- Faculty Master (`apps.faculty`) and Batch faculty associations
- Admission / student collection services (`apps.finance.services`) — student cash only
- Centre authorization (`apps.core` CF helpers)
- Payment / reverse patterns from expense payments — pattern reference only; separate domain models expected
- Reporting/dashboard helpers — must not double-count faculty with expense outflows or student collections (P020 risk)

## Duplicate-count risks for P019/P020

1. Faculty payout posted both as Expense and FacultyCompensation.
2. Dashboard “expense payments” including faculty without separate series.
3. Recurring templates used for salary without P019 lifecycle.

## Next step

Await explicit P019 overall scope authorization before models, migrations, or calculations.
