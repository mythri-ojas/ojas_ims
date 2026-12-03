# PostgreSQL concurrency test plan (future isolated environment)

**Status:** NOT EXECUTED — no approved isolated PostgreSQL environment used in P017-B2A.  
**Rule:** Do not connect to Neon or production. SQLite results must not be treated as concurrency proof.

For each scenario use two independent DB connections, barrier synchronization, and assert invariants after both complete (or one fails cleanly).

| # | Scenario | Initial state | Concurrent ops | Expected | Invariants |
| --- | --- | --- | --- | --- | --- |
| 1 | Concurrent payments same admission | ACTIVE schedule; outstanding > sum | Two `record_payment` | Both succeed if within outstanding; else one ValidationError | No overpay; allocations ≤ payment; one ACTIVE schedule |
| 2 | Concurrent payments same installment | One unpaid installment | Two payments targeting capacity | FIFO does not over-allocate installment | ACTIVE alloc sum ≤ installment amount |
| 3 | Concurrent duplicate retries | Same idempotency key | Two identical `record_payment` | Exactly one payment / receipt | Idempotent return of same PK |
| 4 | Payment + reversal | POSTED payment with alloc | Pay new vs reverse existing | Consistent outstanding; Option A reverse only target payment allocs | No orphan alloc; review flagged if needed |
| 5 | Payment + fee-change approve | ACTIVE schedule | Collect vs approve FCR | Admission-first lock serializes; review events durable | Agreed fee matches approved; no duplicate review keys |
| 6 | Payment + schedule activation | DRAFT ready (gate open in future) | Collect vs activate | Either activate sees new payment as stale, or payment allocates after ACTIVE | At most one ACTIVE; no partial baseline |
| 7 | Concurrent replacement activation | Review-required + two drafts attempt | Two activate attempts | One succeeds; other fails cleanly | One ACTIVE; prior SUPERSEDED once |
| 8 | Concurrent review resolution | Open review | Two resolve/activate paths | Single resolution | Review events not double-resolved |
| 9 | Concurrent receipt sequence | Issuance enabled (isolated) | Two issuing payments | Distinct MOT numbers; no gaps from rollback only when TX rolls back | Sequence table consistent |
| 10 | Concurrent baseline capture | Activating schedule | Two baseline captures | Unique (schedule, payment); no duplicates | Baseline = exact POSTED set |
| 11 | Lock order / deadlock | Mixed payment + activate + reverse | Cross-ordered locks | Prefer admission-first; detect/retry deadlocks | No permanent hang; TX abort clean |
| 12 | Rollback + retry | Forced mid-TX failure | Fail then retry | No orphan payment/receipt/alloc/baseline | Full rollback then successful retry |

## Required environment (future)

- Isolated PostgreSQL (non-Neon prod), disposable database
- `config.settings` test profile pointing only at that instance
- Explicit concurrency harness (threads/processes + `psycopg` barriers)
- Pass criteria documented before enabling `schedule_activation_is_ready()`

## Current decision

PostgreSQL concurrency remains an **operational release blocker**. P017-B2A local acceptance does **not** clear this blocker.
