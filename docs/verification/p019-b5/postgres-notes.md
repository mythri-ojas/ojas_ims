# PostgreSQL notes (P019-B5)

SQLite acceptance only. Pending on isolated local PostgreSQL (not Neon):

- EXPLAIN for annotated entitlement register / outstanding / report overview
- Concurrent report reads vs payout mutations
- TruncMonth / `reversed_at__date` timezone behaviour under PostgreSQL

No new migration in B5; schema remains `finance.0022`.
