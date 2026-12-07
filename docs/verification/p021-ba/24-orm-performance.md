# ORM / dashboard budget

```
counsellor_build_queries=64
director_build_queries=340
director_http_queries=342
http_overhead_vs_build=2
context_budget=351
UNIFIED_DASHBOARD_QUERY_BUDGET=220
EXPENSE_DASHBOARD_QUERY_BUDGET=50
FACULTY_DASHBOARD_QUERY_BUDGET=45
b6_smoke_harness=<200 admin HTTP (light population)
b6_adjustment=120_to_200_smoke_only
justification=Director composed budget includes accepted UNIFIED(220)+EXPENSE(50)+FACULTY(45)+base; build stays within budget+15; HTTP overhead is session/auth/messages only (<=2); B6 200 smoke is not a raise of UNIFIED_DASHBOARD_QUERY_BUDGET.
sqlite_note=not PostgreSQL EXPLAIN evidence; F-PG-01 remains OPEN
```

B6 120→200 was admin HTTP smoke only. Director composed budget remains UNIFIED(220)+EXPENSE(50)+FACULTY(45)+base. Build within budget+15; HTTP overhead 2 queries. No N+1 signal. SQLite ≠ PostgreSQL EXPLAIN.
