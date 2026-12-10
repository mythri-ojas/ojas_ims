# ORM consolidation notes (P018-BA)

Prior phase evidence:

- B5A: recurring register bounded helpers
- B6A: report aggregates via subquery / Exists / grouped annotate (`orm-notes.md`)
- B7A: dashboard fixed expense budget delta; Counsellor incurs zero expense aggregates

BA verification reuses dashboard query budget assertion (`dashboard_query_budget + 8` slack) and confirms no finance `0019` migration.

Synthetic 0/10/100/500/1000 population EXPLAIN against PostgreSQL: **pending** isolated local PostgreSQL (not Neon). SQLite suite is not production PG proof.
