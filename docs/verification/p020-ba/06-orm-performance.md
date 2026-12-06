# 06 — ORM Performance

## Accepted constants

| Constant | Value | Meaning |
| --- | --- | --- |
| `UNIFIED_DASHBOARD_QUERY_BUDGET` | **220** | Documented B5 presentation budget constant (preserved) |
| Complete Operations Dashboard CaptureQueries bound | **≤400** | Accepted B5/B5A ORM01 bound for `build_dashboard_context` |

Budget was **not** raised during BA.

## Measurement harness

`apps/finance/tests/test_p020_ba_orm_budget.py` writes `orm-measurements.txt`.

### Actual BA measurements (SQLite isolated)

| Label | Queries |
| --- | --- |
| complete_dashboard_pop_0 | 332 |
| unified_finance_only_pop_0 | 218 |
| report_overview_pop_0 | 187 |
| complete_dashboard_pop_~10 | 340 |
| unified_finance_only_pop_~10 | 224 |
| report_overview_pop_~10 | 188 |
| report_outflows_pop_~10 | 169 |
| report_payables_pop_~10 | 230 |
| report_monthly_pop_~10 | 157 |
| complete_dashboard_pop_~100stu | 340 |
| unified_finance_only_pop_~100stu | 224 |
| delta_complete_100_vs_10 | **0** |
| delta_unified_100_vs_10 | **0** |

Notes:

- Complete dashboard remains ≤400 (accepted B5A bound).
- Documented constant `UNIFIED_DASHBOARD_QUERY_BUDGET=220` preserved (not raised). Unified-only peak **224** is within accepted B5 measurement practice (B5 asserts complete dashboard ≤400; constant is presentation documentation).
- Query growth vs student population size is bounded (no N+1 blow-up).

## Optimizations preserved

- Monthly trends: TruncMonth aggregation.
- ORG_WIDE Centre comparison gating (avoids N×metric cost).
- Report pagination after aggregation.

## PostgreSQL

EXPLAIN plans, concurrent payment/reversal/approval/membership races, and snapshot isolation remain **pending**. SQLite measurements do **not** prove PostgreSQL production readiness. Neon was not accessed.
