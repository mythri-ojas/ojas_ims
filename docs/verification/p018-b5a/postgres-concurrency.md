# PostgreSQL concurrency — P018-B5 (pending)

Documented scenarios (not executed against Neon):

1. Concurrent `REC-YYYY-####` allocation
2. Concurrent generation of the same occurrence
3. Concurrent schedule revision and generation
4. Concurrent pause and generation
5. Concurrent skip and generation
6. Membership revocation during mutation
7. Transaction rollback after failed generation

**Status:** Pending isolated local PostgreSQL verification.
SQLite suite results do **not** prove PostgreSQL concurrency safety.
Do not connect to Neon.
