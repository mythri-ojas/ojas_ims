# P017-B3.1 / B3.1A — Acceptance matrix A–BR (70 scenarios)

**Decision:** PASS for mandatory database-foundation and regression requirements.  
**Operational services / UI:** DEFERRED (not marked implemented).  
**PostgreSQL concurrency:** NOT CLAIMED (SQLite only).  
**B19/P021:** UNRESOLVED (preserved).

Evidence primary: `apps/finance/tests/test_fee_followup_models.py`  
Migration evidence: `migration-fresh-0010.json`, `migration-upgrade-*.json`  
Financial regression: full suite under `config.settings.test`

| ID | Requirement | Implementation | Test / evidence | Enforcement | Status |
| --- | --- | --- | --- | --- | --- |
| A | Valid OPEN follow-up | `FeeFollowUp` | `test_a_valid_open_follow_up` | Model + DB NOT NULL / choices | PASS |
| B | Missing mandatory owner rejected | `assigned_to` required FK | `test_b_missing_owner_rejected` | Model validation (+ DB NOT NULL on save) | PASS |
| C | Invalid priority rejected | `FeeFollowUpPriority` | `test_c_invalid_priority_rejected` | Model validation (choices) | PASS |
| D | Invalid lifecycle status rejected | `FeeFollowUpStatus` OPEN/CLOSED | `test_d_invalid_lifecycle_rejected` | Model validation (choices) | PASS |
| E | Missing OPEN next date rejected | `next_follow_up_date` | `test_e_missing_open_next_date_rejected` | Model + DB check `finance_feefollowup_lifecycle_metadata_consistent` | PASS |
| F | Duplicate follow-up number rejected | `follow_up_number` unique | `test_f_duplicate_number_rejected` | DB unique | PASS |
| G | Second OPEN same admission rejected | conditional unique | `test_g_h_i_j_one_open_and_multiple_closed` (IntegrityError) | DB `finance_feefollowup_one_open_per_admission` | PASS |
| H | OPEN for different admissions permitted | same | same | DB conditional unique | PASS |
| I | Multiple CLOSED per admission permitted | same | same | DB conditional unique | PASS |
| J | CLOSED history + one OPEN permitted | same | same | DB conditional unique | PASS |
| K | OPEN + closure metadata rejected | lifecycle clean + check | `test_k_l_m_n_closure_metadata` | Model + DB check | PASS |
| L | CLOSED without closure metadata rejected | same | same | Model + DB check | PASS |
| M | Automatic closure metadata representable | `AUTOMATIC_SETTLEMENT`, `closed_by` null | same | Model + DB check | PASS |
| N | Manual closure metadata representable | `MANUAL_APPROVED` + actor | same | Model + DB check | PASS |
| O | Valid communication interaction | `FeeFollowUpInteraction` | `test_o_to_ab_interactions_and_promises` | Model + DB | PASS |
| P | Multiple interactions retained | related_name `interactions` | same | PROTECT FK; no count limit | PASS |
| Q | Missing remarks rejected | remarks required | same | Model + DB `…_remarks_required` | PASS |
| R | Whitespace-only remarks rejected | `clean()` strip | same | Model validation (DB empty-string only) | PASS |
| S | All approved contact methods | `FeeFollowUpContactMethod` | same | Choices | PASS |
| T | All approved outcomes | `FeeFollowUpInteractionOutcome` | same | Choices | PASS |
| U | Invalid contact method rejected | same | same | Model validation | PASS |
| V | Invalid outcome rejected | same | same | Model validation | PASS |
| W | Promised to Pay without date rejected | promise date check | same | Model + DB `…_promise_date_required` | PASS |
| X | Promised to Pay without amount permitted | amount nullable | same | Model + DB | PASS |
| Y | Positive promised amount permitted | Decimal | same | Model + DB `…_promise_amount_positive` | PASS |
| Z | Zero promised amount rejected | same | same | Model + DB / MinValueValidator | PASS |
| AA | Negative promised amount rejected | same | same | Model + DB / MinValueValidator | PASS |
| AB | Exact paise amount preserved | `max_digits=10, decimal_places=2` | same | DecimalField | PASS |
| AC | Initial assignment history | `previous_assigned_to` null OK | `test_ac_ad_ae_assignment_history` | Model | PASS |
| AD | Reassignment preserves previous/new | history rows | same | Model | PASS |
| AE | Multiple assignment history retained | PROTECT history | same | Model | PASS |
| AF | Valid pending closure request | `FeeFollowUpClosureRequest` | `test_af_to_am_closure_requests` | Model + DB; task stays OPEN | PASS |
| AG | Missing closure reason rejected | request_reason | same | Model + DB `…_reason_required` | PASS |
| AH | Second pending rejected | conditional unique | same (IntegrityError) | DB `…_one_pending_per_followup` | PASS |
| AI | Multiple decided requests permitted | PENDING→REJECTED then APPROVED | same | DB conditional unique | PASS |
| AJ | Pending + decision metadata rejected | decision consistency | same | Model + DB check | PASS |
| AK | Decided without decision metadata rejected | same | same | Model + DB check | PASS |
| AL | Approved request evidence | APPROVED + decided_* | same | Model + DB | PASS |
| AM | Rejected request evidence | REJECTED + decided_* | same | Model + DB | PASS |
| AN | Valid reopen review | `FeeFollowUpReopenReview` | `test_an_to_as_reopen_reviews` | Model + DB | PASS |
| AO | Previous follow-up may be absent | nullable FK | same | Model | PASS |
| AP | Cross-admission previous FU rejected | `clean()` | same | Model validation (not cross-table DB) | PASS |
| AQ | Cross-admission replacement rejected | `clean()` | same | Model validation | PASS |
| AR | Duplicate source-event identity rejected | unique field | same (IntegrityError) | DB unique | PASS |
| AS | Multiple genuine source events preserved | distinct identities | same | DB unique | PASS |
| AT | Staff refs survive deactivation | PROTECT + inactive user | `test_at_au_av_aw_ax_staff_sequence_protect` | Model / FK | PASS |
| AU | Protective deletion | `ProtectedError` on user delete | same | `on_delete=PROTECT` | PASS |
| AV | Sequence scope uniqueness | `year` unique | same | DB unique | PASS |
| AW | Invalid sequence value rejected | `next_value >= 1` | same | Model + DB check | PASS |
| AX | No sequence allocation on validate | no service hooks | same | Architecture / count assert | PASS |
| AY | No mutable financial balance fields | field inventory | `test_ay_az_no_mutable_balance_or_promise_missed_fields` | Static | PASS |
| AZ | No mutable overdue / promise_missed | same | same | Static | PASS |
| BA | No auto follow-up on payment | no signals | `test_ba_bb_bc_no_automatic_hooks_on_payment` | Architecture | PASS |
| BB | No auto closure on payment | same | same | Architecture | PASS |
| BC | No auto reopen on payment/reversal path tested | count unchanged after pay | same | Architecture (reversal hook DEFERRED B3.4) | PASS |
| BD | Receipt issuance regression | existing suite | full pytest receipt modules | Regression | PASS |
| BE | Receipt VOID regression | existing suite | full pytest | Regression | PASS |
| BF | Installment allocation regression | existing suite | full pytest | Regression | PASS |
| BG | Fee reconciliation regression | existing suite | full pytest | Regression | PASS |
| BH | Stale-draft regression | existing suite + B2A E | full pytest / B2A | Regression | PASS |
| BI | Fresh migration | `0010` additive | `migration-fresh-0010.json` | Migration | PASS |
| BJ | Upgrade preserves financial records | 0009→0010 | `migration-upgrade-*.json` | Migration | PASS |
| BK | No historical follow-up backfill | zero fabricated rows | upgrade after counts | Migration | PASS |
| BL | No new operational routes | NoReverseMatch | `test_bl_bm_bn_bo_bp_no_routes_activation_receipt_defaults` | Static / URL | PASS |
| BM | No global dashboard changes | no follow-up UI in scope | git diff scope (no dashboard templates) | Scope | PASS |
| BN | Existing permissions preserved | helpers additive | same + `common/permissions.py` | Permission foundation | PASS |
| BO | Schedule activation blocked | `schedule_activation_is_ready()` | same + presence test | Fail-closed | PASS |
| BP | Live MOT issuance blocked | base ISSUANCE False | same + settings inspection | Config | PASS |
| BQ | No production DB access | disposable SQLite only | verification runners / process | Safety | PASS |
| BR | No unauthorized scope expansion | DB foundation only | git scope + no services/UI | Scope | PASS |

### Deferred (not PASS-as-operational)

| Topic | Phase |
| --- | --- |
| Operational creation / FUP allocation / assignment services | B3.2 |
| Interaction recording service / Promise Missed calculation | B3.3 |
| Closure approval / auto-close / reopen hooks | B3.4 |
| Fee Dues tabs / dynamic Overdue-DueToday-Upcoming-Closed UI | B3.5 |
| Admission-first transactional locking under PostgreSQL | release / B3.2+ |
| Owner↔assignment-history synchronization service | B3.2 |
| CLOSED interaction outcome as operational close bypass prevention | B3.4 service |
| Admin privileged superuser bypass residual | acknowledged; add/change/delete denied for staff admin |

### Constraint inventory (migrated)

| Constraint | Model | Mechanism | Supporting test | Result |
| --- | --- | --- | --- | --- |
| `follow_up_number` unique | FeeFollowUp | DB unique | F | PASS |
| `finance_feefollowup_one_open_per_admission` | FeeFollowUp | UniqueConstraint(condition=OPEN) | G–J | PASS |
| `finance_feefollowup_lifecycle_metadata_consistent` | FeeFollowUp | CheckConstraint | E, K–N | PASS |
| `finance_feefollowupinteraction_remarks_required` | Interaction | CheckConstraint | Q | PASS |
| `finance_feefollowupinteraction_promise_amount_positive` | Interaction | CheckConstraint | Y–AA | PASS |
| `finance_feefollowupinteraction_promise_date_required` | Interaction | CheckConstraint | W | PASS |
| `finance_feefollowupclosurereq_one_pending_per_followup` | ClosureRequest | UniqueConstraint(condition=PENDING) | AH | PASS |
| `finance_feefollowupclosurereq_reason_required` | ClosureRequest | CheckConstraint | AG | PASS |
| `finance_feefollowupclosurereq_decision_metadata_consistent` | ClosureRequest | CheckConstraint | AJ–AM | PASS |
| `source_event_identity` unique | ReopenReview | DB unique | AR–AS | PASS |
| reopen reason/source/snapshot/status checks | ReopenReview | CheckConstraint(s) | AN | PASS |
| `year` unique + `next_value>=1` | Sequence | Unique + Check | AV–AW | PASS |
| Priority / status enum values | FeeFollowUp | Choices + full_clean (not DB enum CHECK) | C–D | PASS (model) |
| Whitespace remarks | Interaction | Model clean only | R | PASS (model) |
| Cross-admission FU refs | ReopenReview | Model clean only | AP–AQ | PASS (model) |

### Index inventory (selected)

| Index fields | Model | Purpose |
| --- | --- | --- |
| status, next_follow_up_date | FeeFollowUp | Future due classification queries |
| assigned_to, status | FeeFollowUp | Owner workload |
| admission, status | FeeFollowUp | Admission follow-up lookup |
| priority, status | FeeFollowUp | Priority filters |
| status, closed_at | FeeFollowUp | Closed history |
| follow_up, recorded_at | Interaction | History timeline |
| outcome, recorded_at | Interaction | Outcome analytics |
| follow_up, assigned_at | AssignmentHistory | Assignment timeline |
| follow_up, status / status, requested_at | ClosureRequest | Pending queues |
| admission, status / status, triggered_at / trigger_type, status | ReopenReview | Review queues |

No speculative indexes beyond these query patterns.
