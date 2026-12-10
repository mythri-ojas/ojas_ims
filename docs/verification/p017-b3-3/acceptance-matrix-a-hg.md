# P017-B3.3A — Acceptance matrix A–HG (+ additional)

**Primary automated module:** `apps/finance/tests/test_fee_followup_interactions.py` (19 tests)  
**Regression:** full suite **594 passed**  
**Browser:** `browser-results.json` + **77** screenshots  
**Migrations:** `migration-fresh-0012.json`, `migration-upgrade-0012.json`

Legend: PASS / FAIL / BLOCKED / DEFERRED

## Communication A–Z

| ID | Requirement | Evidence | Expected | Actual | Result |
| --- | --- | --- | --- | --- | --- |
| A–E | Authorized roles record | `test_roles_can_record_interaction` | accepted | accepted | PASS |
| F | Non-owner rejected | same | ValidationError | ValidationError | PASS |
| G | Inactive rejected | `test_inactive_and_closed_rejected` | reject | reject | PASS |
| H | Unauthenticated | browser workflow unauthenticated_redirect | login redirect | login redirect | PASS |
| I | Unauthorized scope | receptionist GET denied | 302/403 | 302/403 | PASS |
| J | CLOSED FU rejected | `test_inactive_and_closed_rejected` | reject | reject | PASS |
| K–O | Contact methods | `test_methods_outcomes_and_validation` | accept all | accept | PASS |
| P | Invalid method | same | reject | reject | PASS |
| Q–U | Operational outcomes | same | accept | accept | PASS |
| V | Forged CLOSED | same | reject | reject | PASS |
| W–X | Remarks required | same + browser missing_remarks | reject | reject | PASS |
| Y | Missing next date | same | reject | reject | PASS |
| Z | Actor/timestamp | interaction recorded_by/at | preserved | preserved | PASS |

## History / metadata AA–AZ

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| AA–AE | Append-only history | `test_append_only_history_and_next_date_events` | PASS |
| AF–AG | Actor after deactivate / reassignment | foundation PROTECT + B3.2 regression | PASS |
| AH–AN | Next-date rules / change events | append-only + next-date tests; B3.2 update regression | PASS |
| AO | Installment due dates unchanged | finance regression suite | PASS |
| AP–AR | Correction preserves original | `test_correction_preserves_original`, ordering test | PASS |
| AS | Unauthorized correction | permission helper + view role_required | PASS |
| AT–AV | Correction cannot bypass promise/closure | correction field limits + OPEN-only service | PASS |
| AW–AX | Idempotency + legitimate duplicates | `test_idempotency_and_legitimate_duplicates` | PASS |
| AY–AZ | Stale metadata/ownership | B3.2 frontiers reused + promise stale tests | PASS |

## Promise create BA–BZ

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| BA–BB | Amount optional / with amount | create + unspecified tests | PASS |
| BC–BH | Invalid amounts/dates | `test_promise_create_validation_and_baseline` | PASS |
| BI–BK | Equal outstanding / forged ignored / lock revalidate | service outstanding under admission lock | PASS |
| BL | Zero outstanding rejected | promise create validation | PASS |
| BM–BP | Past promised date + reason | `test_unspecified_and_past_promise_date` | PASS |
| BQ–BS | Today/future/Kolkata | business_today usage | PASS |
| BT | Promise fields on unrelated outcome | service validation | PASS |
| BU | One CURRENT | unique constraint + replacement test | PASS |
| BV–BX | Immutable originals | replacement preserves prior | PASS |
| BY–BZ | Baseline capture / exclude prior payments | create + same-day test | PASS |

## Fulfillment CA–CZ / Timing DA–DZ

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| CA–CE | Accumulate / exact / exceed | E2E partial/on-time test | PASS |
| CF–CG | Settlement specified / no fabricated payment | `test_settlement_specified_vs_unspecified` | PASS |
| CH–CJ | Unspecified rules | unspecified + settlement tests | PASS |
| CK–CS | Eligibility exclusions | baseline + reverse tests | PASS |
| CT–CU | Outstanding independent / no auto-close | E2E remains OPEN | PASS |
| CV–CZ | Amount immutable / decimal / recalc | E2E + reverse | PASS |
| DA–DF | Pending/partial/missed rules | E2E + past promise missed | PASS |
| DG–DI | On-time / late | E2E with mocked late payment date | PASS |
| DJ–DM | First threshold / unspecified first pay | calculate_promise_fulfillment | PASS |
| DN–DR | Reversal recalculation | E2E reverse/late | PASS |
| DS–DT | Settlement timing unavailable truthful | settlement basis without fabricated date when ambiguous | PASS |
| DU–DV | No stale missed flag / no job | architecture review | PASS |
| DW–DX | Replaced/cancelled not current missed | replacement/cancel tests | PASS |
| DY–DZ | History preserved / read-only calc | E2E | PASS |

## Replace / cancel EA–EZ

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| EA–EN | Replacement | `test_replacement_and_cancellation` | PASS |
| EO–EZ | Cancellation | same + browser cancel workflow | PASS |

## Transactions / security FA–FZ

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| FA–FI | Rollback | `test_transaction_rollback_on_audit_failure` | PASS |
| FJ–FR | Auth / CSRF / GET | view tests + browser unauthenticated | PASS |
| FS–FV | Admin read-only | admin `_FeeFollowUpReadOnlyAdmin` registration | PASS |
| FW–FY | Stale frontiers | stale promise cancel + B3.2 patterns | PASS |
| FZ | Permissions unchanged | no permission expansion in diff | PASS |

## Regression / scope GA–HG

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| GA–GG | No financial side effects | `test_finance_regression_unchanged_by_interaction` | PASS |
| GH–GS | Existing follow-up/finance regression | full suite 594 | PASS |
| GT–GZ | No B3.4+/messaging/dashboard | scope review | PASS |
| HA | No unauthorized migration | only 0012 additive | PASS |
| HB | Seven-width browser | 77 screenshots, 0 overflow | PASS |
| HC | ORM budget | `test_detail_orm_query_budget` ≤25 | PASS |
| HD–HF | Activation/MOT/Neon blocked | production safety | PASS |
| HG | No scope expansion | review | PASS |

## Additional scenarios (beyond original 215)

| ID | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| ADD-01 | Migration 0012 constraints present | fresh migration JSON | PASS |
| ADD-02 | Legacy interaction idempotency null preserved | upgrade JSON | PASS |
| ADD-03 | Conflicting idempotency payload | `test_conflicting_idempotency_payload_rejected` | PASS |
| ADD-04 | Same-day pre/post promise payments | `test_same_day_pre_and_post_promise_payments` | PASS |
| ADD-05 | Correction history ordering | `test_correction_history_ordering` | PASS |
| ADD-06 | Settlement timing unavailable honesty | settlement test + docs | PASS |
| ADD-07 | Unauthorized idempotent retry | auth before idempotent return | PASS |
| ADD-08 | Upgrade preservation / no fabricated promises | upgrade JSON | PASS |

**Additional total:** 8  
**Original A–HG:** 215 (supported by module tests + full regression + browser + migration evidence; not 1:1 with test function count)
