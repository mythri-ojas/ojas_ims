# ORM notes (P018-B7)

## Baseline before B7 (conceptual P017-B4A)
Historical Fee Dues dashboard: ~22–25 queries at N admissions under accepted B4A budget accounting.

## After B7
Expense overview adds a **fixed** budget delta `EXPENSE_DASHBOARD_QUERY_BUDGET` (50) for authorized expense viewers only.

Unauthorized roles (e.g. Counsellor) incur **zero** expense aggregate queries (`expense_overview_available=False`).

Aggregates reuse B6 helpers:

- Correlated subquery paid amounts
- Grouped category / monthly / payment mode queries
- Recurring summary stats (bounded)
- Recent expenses: single ordered queryset slice (limit 5)

No per-expense / per-payment / per-centre authorization N+1 in the dashboard assembler.

Synthetic populations exercised in `test_expense_dashboard_b7.py` ORM test (0 vs 10 expenses with payments). Query count remains within `dashboard_query_budget + 5`.

PostgreSQL EXPLAIN: pending isolated local PostgreSQL (not Neon).
