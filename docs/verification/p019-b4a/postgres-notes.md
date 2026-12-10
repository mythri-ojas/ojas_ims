# PostgreSQL concurrency / EXPLAIN — pending

P019-B4A acceptance used isolated SQLite (`config.settings.test`).

## Not proven on PostgreSQL

- Concurrent FCPAY sequence allocation under contention
- Concurrent payouts against the same outstanding balance
- Concurrent duplicate/idempotent requests
- Concurrent reversal vs payout
- Concurrent cancellation vs payout
- Concurrent reopen vs payout
- Membership revocation during mutation
- EXPLAIN plans for entitlement/payment registers and outstanding aggregates

## Design notes (SQLite-verified)

- `select_for_update(of=("self",))` on entitlement before payout and on payout before reverse
- Atomic `@transaction.atomic` for record/reverse
- Sequence row lock in `allocate_payout_number`
- Durable idempotency key unique constraint

SQLite acceptance is **not** PostgreSQL concurrency proof. Do not connect to Neon for this gate.
