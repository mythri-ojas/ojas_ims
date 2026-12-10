# P017-B2A requirement traceability

## Decision buckets

| Bucket | Decisions | Status |
| --- | --- | --- |
| Implemented installment | FD-01…FD-11 (C33); D-P017 schedule/dues decisions used by B1–B2.5 (C34); RC01–RC16 (C38); BD-Z1 / BD-P1; OD01–OD22 (C39); migration 0009 watermarks | Implemented + locally accepted |
| Deferred fee follow-ups | Follow-up owner/history/closure/reopen (B3) | **Deferred — P017-B3** |
| Deferred dashboard KPIs | Global Dues Follow-ups cards (OD21 / B4) | **Deferred — P017-B4** |
| Operational release | PostgreSQL concurrency; B19/P021; UAT; activation authorization; MOT cutover | **Release blockers** |

## Implemented requirement → evidence map

| Requirement cluster | Model / service | View / template | Automated test | Evidence | Result |
| --- | --- | --- | --- | --- | --- |
| Authoritative ledger (agreed / POSTED paid / outstanding) | `Admission`, `Payment`, `services.admission_financial_summary` | Admission detail; Fee Dues | payment + dues suites | p017-b1…b2-5 | PASS |
| Schedule foundation | `FeeSchedule`, `FeeInstallment` / `0006` | Configure / detail / history | `test_fee_schedule_models`, config suite | p017-b2-2 | PASS |
| Draft configuration | `create_draft_fee_schedule`, `revise_draft_fee_schedule` | schedule forms | `test_fee_schedule_config` | p017-b2-2 | PASS |
| Baseline identity | `FeeScheduleBaselinePayment` / `0007` | (internal) | `test_fee_allocation` | p017-b2-3 | PASS |
| FIFO allocation | `allocate_payment_fifo` | (via collect payment) | `test_fee_allocation` | p017-b2-3 | PASS |
| Allocation reverse Option A | `reverse_allocations_for_payment` | reverse payment UI | `test_fee_reconciliation` | p017-b2-4 | PASS |
| Review events / resolution | `FeeScheduleReviewEvent` / `0008` | review workspace | reconciliation + B2A A–D | p017-b2-4 | PASS |
| Empty replacement BD-Z1 | `prepare_review_replacement_schedule` | empty replacement UI | recon + B2A D | p017-b2-4 | PASS |
| Stale-draft watermarks | `draft_is_stale`, `0009` fields | draft stale warning | recon + B2A E | p017-b2-5 | PASS |
| Installment paid/remaining/status | `fee_installments.py` | admission/schedule detail | `test_fee_installments` | p017-b2-5 | PASS |
| Due / overdue / aging OD01–OD22 | `fee_installments.py`, `fee_dues.py` | Fee Dues cards/filters | installments + B2A A/F | p017-b2-5 | PASS |
| Activation foundation (synthetic) | `execute_schedule_activation_transaction` | blocked public activate | B2A A–E + guard | this pack | PASS |
| Operational activation RC16/OD22 | `schedule_activation_is_ready` False | activate view | B2A guard + CG | this pack | PASS (blocked) |
| Receipt documentary ledger | `Receipt`, issuance/VOID | receipt PDF/history | receipt suites + B2A receipt | p016 / B2A | PASS |
| Fee follow-ups | — | — | — | — | DEFERRED B3 |
| Dashboard dues KPIs | — | dashboard placeholder | CO smoke | — | DEFERRED B4 |
