# P021 PostgreSQL Verification Plan (F-PG-01)

**Status:** PENDING — do not access Neon / production.

## Environment
- Authorized isolated PostgreSQL only (non-Neon prod)
- Same migrations through finance.0023
- `config.settings.test` adapted for PG DSN without production credentials

## Cases
1. Concurrent `record_payment` overpay race under `select_for_update`
2. Concurrent expense approval / payment
3. Concurrent attachment count vs max 10
4. Receipt MOT sequence uniqueness under concurrency
5. Fee allocation consistency under concurrent payments
6. LoginThrottle concurrency
7. EXPLAIN on dashboard/unified report hot paths (document plans; not SQLite)

## Acceptance
- No double MOT / double post / overpay
- Unique constraint violations handled safely
- Evidence pack under future infra verification folder

## Explicit non-claims
SQLite sequential tests ≠ PG row-lock proof.
