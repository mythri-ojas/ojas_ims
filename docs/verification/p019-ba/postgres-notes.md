# P019-BA PostgreSQL notes

No authorized isolated PostgreSQL environment was used for this consolidated acceptance.

## Remaining blockers (unchanged)

1. EXPLAIN for faculty compensation aggregations (reports + dashboard helper)
2. Concurrent Centre-scoped reads/writes under load
3. Index confirmation on production-like planner statistics

Do not treat SQLite flat query counts (B6: helper 29 / dashboard 114) as PostgreSQL proof.
Do not connect to Neon.
