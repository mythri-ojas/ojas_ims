# P017-B3.4 — PostgreSQL concurrency readiness (plan only)

**Status:** Release blocker — **NOT EXECUTED**. SQLite migration and lifecycle acceptance does not prove PostgreSQL concurrency for closure, approval, settlement, or reopen paths.

## Lock order (admission-first)

1. `Admission` (`select_for_update`)
2. `FeeFollowUp` (OPEN row or target CLOSED row for reopen evidence)
3. Pending `FeeFollowUpClosureRequest` / current `FeeFollowUpPaymentPromise`
4. `FeeFollowUpReopenReview` (PENDING row when settling or resolving)
5. Create interaction / promise / baseline / change event / closure side-effects

Do not acquire Payment / ReceiptSequence / FeeSchedule locks before the admission row unless an approved service already defines that order and B3.4 lifecycle code follows it.

## Planned isolated PostgreSQL cases

| Case | Initial state | Concurrent actions | Expected invariant |
| --- | --- | --- | --- |
| Dual closure request | OPEN FU, no PENDING closure | two submitters | exactly one PENDING per follow-up; duplicate idempotency returns same row |
| Approve vs withdraw | one PENDING closure | approve + withdraw race | exactly one terminal status; follow-up OPEN or CLOSED consistently |
| Approve vs settlement | OPEN FU + PENDING closure | payment to zero + manual approve | one CLOSED path; other request SUPERSEDED_BY_SETTLEMENT or rejected |
| Settlement vs reopen | CLOSED FU (automatic) | concurrent payment reversal + director resolve | one PENDING reopen review per source_event_identity |
| Reopen resolve vs new FU | PENDING review | two resolve actions | one RESOLVED review; one OPEN follow-up per admission |
| Automatic settle vs manual close | OPEN FU + promise | settlement service + closure approve | admission remains financially consistent; promises ended once |
| Promise end vs replace | CURRENT promise | closure ends promise + counsellor replace | one terminal promise lifecycle; no double CURRENT |
| Concurrent reopen settlement | PENDING review after reversal | two settlement handlers | one AUTOMATICALLY_SETTLED resolution; idempotent on source identity |
| Duplicate resolution key | PENDING review | same resolution_idempotency_key | single resolved row; conflicting payload rejected |
| FUP sequence vs create | no OPEN FU on admission | concurrent follow-up creates | unique follow_up_number; sequence monotonic per year |

## Environment rules

- Use a disposable PostgreSQL instance or container dedicated to verification.
- **Do not** use Neon production or shared staging credentials.
- Each case seeds synthetic admissions/payments only; tear down schemas after the run.
- Record JSON evidence per case (connection ids, final row counts, terminal statuses) in a future `docs/verification/p017-b3-4/postgresql-concurrency/` folder when executed.

## Release gate

B3.4 lifecycle features remain **blocked for production concurrency claims** until this plan is executed and all invariants pass on PostgreSQL.