# P017-B3.3 — PostgreSQL concurrency readiness (plan only)

**Status:** Release blocker — **NOT EXECUTED**. SQLite acceptance does not prove PostgreSQL concurrency.

## Lock order (admission-first)

1. `Admission` (`select_for_update`)
2. `FeeFollowUp`
3. Current `FeeFollowUpPaymentPromise` (replace/cancel)
4. Create interaction / promise / baseline / correction / change event

Do not reverse this order with Payment / ReceiptSequence / FeeSchedule locks from financial services.

## Planned isolated PostgreSQL cases

| Case | Initial state | Sync | Expected invariant |
| --- | --- | --- | --- |
| Concurrent promise create | OPEN FU, no CURRENT | two connections | exactly one CURRENT |
| Concurrent replace | one CURRENT | two replacements | one CURRENT; loser rolls back |
| Replace vs cancel | one CURRENT | race | exactly one terminal outcome |
| Promise create vs payment | OPEN FU | concurrent collect | baseline includes/excludes correctly under admission lock |
| Promise create vs reverse | baseline payment | concurrent reverse | baseline identity retained; fulfillment recalculated |
| Promise create vs fee approve | OPEN FU | concurrent approve | outstanding revalidated under lock |
| Interaction vs reassign | OPEN FU | concurrent | stale assignment rejected or both serialize |
| Interaction vs metadata | OPEN FU | concurrent | stale change-event rejected or both serialize |
| Duplicate submission | same idempotency key | two connections | one interaction; conflicting payload rejected |

Neon / production must not be used for this plan.
