# PostgreSQL limitations (P018-BA)

Pending against approved isolated local PostgreSQL only:

- Concurrent EXP/EXPPAY/REC numbering
- Concurrent approval / payment / reverse / recurring generate
- Membership revocation during mutation
- EXPLAIN for register/report/dashboard aggregations

Do not connect to Neon. SQLite acceptance is not concurrency proof.
