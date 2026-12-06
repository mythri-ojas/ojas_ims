# PostgreSQL compatibility — P018-B6 (pending)

Reviewed for PG compatibility: Decimal aggregates, TruncMonth, `__date` on DateTimeField, Exists/Subquery, Coalesce.

Execute only against approved isolated local PostgreSQL if available.
Do not connect to Neon.
SQLite suite does not prove production PostgreSQL behaviour.
