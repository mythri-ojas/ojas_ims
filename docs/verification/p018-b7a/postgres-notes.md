# PostgreSQL compatibility — P018-B7 (pending)

Dashboard expense queries reuse B6 aggregates (Decimal, TruncMonth, Exists/Subquery, timezone date filters).

Execute only against approved isolated local PostgreSQL if available.
Do not connect to Neon.
SQLite suite does not prove production PostgreSQL behaviour.
