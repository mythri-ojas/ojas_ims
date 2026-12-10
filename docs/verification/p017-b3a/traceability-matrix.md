# P017-B3A Consolidated Decision Traceability

Acceptance verification only (C46). Decision text retrieved from `docs/DECISION_LOG.md`, `docs/FEE_DUES_FOLLOWUP_SPECIFICATION.md`, and B3.x verification READMEs.

| Decision set | Requirement focus | Implementing service / query | Model / constraint | Permission | Test / evidence | Status | Limitation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FD01–FD11 | Manual dues, schedules, follow-up roles, auto-close at zero | `fee_dues.py`, `fee_schedules.py`, `fee_followup_lifecycle.close_fee_followup_on_settlement` | FeeSchedule / FeeFollowUp | `can_view_fee_dues`, FU view/create | B1–B3.4 suites; B3A E2E A | PASS | Dashboard FD-10 deferred B4 |
| Installment / scheduling (C34 D-P017-01…08) | Remaining outstanding, FIFO, versions | `fee_schedules.py`, `fee_allocation.py` | FeeSchedule, FeeInstallment, baselines | configure / review roles | B2.x / B2A evidence | PASS | Activation BLOCKED |
| RC01–RC16 | Reconciliation, review events | `fee_reconciliation.py` | FeeScheduleReviewEvent | Director/Admin resolve | `docs/verification/p017-b2-4/` | PASS | Independent of reopen reviews |
| OD01–OD22 | Due / overdue / aging classification | `fee_installments.py` | dynamic annotations | fee dues view | B2.5A + installment tests | PASS | Confirmed totals exclude review-required |
| FU01–FU12 | Foundation models, one OPEN, FUP sequence | `fee_followups.py`, migration 0010 | FeeFollowUp* | FU helpers | `docs/verification/p017-b3-1/` | PASS | — |
| FC01–FC05 | Create / assign / reassign / metadata | `create_fee_followup`, `reassign_fee_followup`, `update_fee_followup` | AssignmentHistory, ChangeEvent | create/assign/update | `docs/verification/p017-b3-2/` | PASS | — |
| FP01–FP12 | Promises, baselines, fulfillment | `fee_followup_interactions.py` | FeeFollowUpPaymentPromise | record interaction | `docs/verification/p017-b3-3/` | PASS | No stored missed flag |
| CL01–CL23 | Closure / settlement / reopen | `fee_followup_lifecycle.py` | 0013 fields | decide / reopen manage | `docs/verification/p017-b3-4/` | PASS | Legacy CLOSED snapshots CL22 |
| SR01–SR04 | Fee-edit / FCR gates | services under admission lock | FeeChangeRequest | approve fee change | lifecycle TC + SR tests | PASS | — |
| TC01–TC07 | Field lengths, snapshots, actors, durability | models + lifecycle + TC suite | constraints | — | `test_fee_followup_lifecycle_tc.py` | PASS | B19/P021 remains |
| WS01–WS12 (C45) | Unified workspace | `fee_dues_workspace.py`, `fee_dues_list` | no schema | fee dues + FU view | B3.5 matrix + B3A tests | PASS | Export deferred WS11 |

## Primary workspace metrics

| Metric | Helper | Scope |
| --- | --- | --- |
| Total Outstanding Fees | `pending_fee_base_queryset` + `aggregate_pending_summary` | Full authorized pending-fee population |
| Confirmed Overdue / Due Today | `aggregate_portfolio_due_summary` | Confirmed scheduled only |
| Active Follow-ups | `count_active_followups` | Distinct OPEN |
| Missed Payment Promises | `count_missed_promise_followups` + FP fulfillment | CURRENT + missed label |
| Pending Reopened Reviews | `count_pending_reopened_reviews` | PENDING only |
| Pending Closure Requests | `count_pending_closure_requests` | PENDING only |
