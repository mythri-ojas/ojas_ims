# P021-B4 — PostgreSQL Concurrency Verification

## Availability

No authorized isolated PostgreSQL (no docker-compose/CI PG service). Neon production access is **forbidden**.

## Status

**F-PG-01 remains OPEN.**

## Prepared scenarios (require isolated PG)

A–J from the B4 authorization: concurrent overpayment, duplicate idempotency, duplicate reverse, approval races, sequence allocation, recurring generation, fee-change vs payment, membership vs mutation.

## SQLite evidence

Sequential equivalents PASS under `config.settings.test` (overpayment rejection, idempotency, duplicate reverse). Not claimed as PostgreSQL proof.
