# P019-B6 PostgreSQL notes

Isolated SQLite acceptance does **not** prove PostgreSQL production performance.

## Pending (unchanged from B5)

- PostgreSQL `EXPLAIN` for dashboard + faculty helper aggregations  
- Concurrent Centre-scoped dashboard reads under load  
- Index confirmation for `approved_at`, `payment_date`, `reversed_at`, `centre_id`

## Observed on SQLite (development acceptance)

- Helper queries flat at **29** for populations 0…1000  
- Full Operations Dashboard flat at **114** (budget 129)  
- No `SUM(DISTINCT …)` monetary aggregations in dashboard helper  
- Top-faculty uses two grouped queries (approved + POSTED paid), not per-faculty N+1

Do not connect to Neon for this phase.
