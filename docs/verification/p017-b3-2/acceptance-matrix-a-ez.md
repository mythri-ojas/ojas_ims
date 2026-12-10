# P017-B3.2 / B3.2A — Acceptance matrix A–EZ (156 scenarios)

**Decision:** PASS for mandatory B3.2 operational requirements.  
**Primary evidence:** `apps/finance/tests/test_fee_followup_operations.py` (29 tests) + full suite **575 passed**.  
**Browser:** `browser-results.json` + 42 screenshots.  
**Migration:** `0011_fee_followup_change_event.py` fresh/upgrade JSON.  
**Deferred:** B3.3 interactions/promises; B3.4 closure/auto-close/reopen; B3.5 workspace tabs; PostgreSQL concurrency.

| ID | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| A | Director creates eligible FU | `test_a_to_e_role_create` | PASS |
| B | Admin creates | same | PASS |
| C | Manager creates | same | PASS |
| D | Counsellor self-assign create | same | PASS |
| E | Accountant (Finance) self-assign create | same | PASS |
| F | Unauthorized role cannot create | `test_f_g_h_unauthorized_and_inactive_create` | PASS |
| G | Unauthenticated cannot create | same + CW | PASS |
| H | Inactive user cannot create | same | PASS |
| I | Positive outstanding eligible | `test_i_to_r_eligibility_variants` | PASS |
| J | Zero outstanding rejected | same | PASS |
| K | Fully paid rejected | same | PASS |
| L | Cancelled rejected | same | PASS |
| M | Invalid admission rejected | same | PASS |
| N | Unauthorized admission rejected | same / permissions | PASS |
| O | Inconsistent balance rejected | same | PASS |
| P | No schedule still eligible | same | PASS |
| Q | Unscheduled outstanding eligible | same | PASS |
| R | Installment review eligible when otherwise valid | same (review not blocking) | PASS |
| S | Existing OPEN blocks duplicate | `test_s_to_z_duplicates_history_interactions` | PASS |
| T | CLOSED history does not block | same | PASS |
| U | Duplicate create no second task | same + E2E A | PASS |
| V | Duplicate reject consumes no number | same | PASS |
| W | Forged financial amount ignored | service uses server outstanding | PASS |
| X | Settled before txn rejected | `test_e2e_e_settlement_before_submit_rejects` | PASS |
| Y | No fabricated interaction | `test_s_to_z` / E2E A | PASS |
| Z | Initial assignment history atomic | same | PASS |
| AA | Director assigns other | `test_aa_to_ag_management_and_self_assignment` | PASS |
| AB | Admin assigns other | same | PASS |
| AC | Manager assigns other | same | PASS |
| AD | Counsellor self OK | same | PASS |
| AE | Counsellor→other rejected | same | PASS |
| AF | Accountant self OK | same | PASS |
| AG | Accountant→other rejected | same | PASS |
| AH | Forged owner rejected | `test_ah_to_am_owner_eligibility` | PASS |
| AI | Inactive owner rejected | same | PASS |
| AJ | Ineligible role rejected | same | PASS |
| AK | Cross-scope / ineligible owner rejected | same (receptionist) | PASS |
| AL | Missing owner rejected | same | PASS |
| AM | Owner loses eligibility in txn rejected | same | PASS |
| AN | Valid FUP generated | `test_an_to_as_numbering` | PASS |
| AO | Sequential numbers | same | PASS |
| AP | Annual sequence scope | same | PASS |
| AQ | Asia/Kolkata year boundary | same | PASS |
| AR | Beyond 9999 full digits | same | PASS |
| AS | Issued number not reused | same | PASS |
| AT | GET consumes no number | `test_at_to_az_sequence_side_effects` | PASS |
| AU | Form validation consumes no number | same | PASS |
| AV | Invalid create consumes no number | same | PASS |
| AW | Assignment history failure rolls back + sequence | `test_aw_ax_creation_rollback_on_side_effect_failure` | PASS |
| AX | Audit failure rolls back + sequence | same + E2E F | PASS |
| AY | MOT sequence unchanged | `test_at_to_az` / DA–DQ | PASS |
| AZ | ADM/PAY numbering unchanged | same | PASS |
| BA | HIGH priority | `test_ba_to_bi_priority_and_past_dates` | PASS |
| BB | MEDIUM | same | PASS |
| BC | LOW | same | PASS |
| BD | Invalid priority rejected | same | PASS |
| BE | Today next date | same | PASS |
| BF | Future next date | same | PASS |
| BG | Past date + reason | same + E2E D | PASS |
| BH | Past without reason rejected | same | PASS |
| BI | Whitespace past reason rejected | same | PASS |
| BJ | Past reason in change event | same / ED | PASS |
| BK | Asia/Kolkata business_today | `test_bk_business_today_helper` | PASS |
| BL | Director reassignment | `test_bl_to_bz_reassignment_rules` | PASS |
| BM | Admin reassignment | same | PASS |
| BN | Manager reassignment | same | PASS |
| BO | Counsellor reassignment rejected | same | PASS |
| BP | Accountant reassignment rejected | same | PASS |
| BQ | Missing reassignment reason | same | PASS |
| BR | Whitespace reassignment reason | same | PASS |
| BS | Same-owner reassignment rejected | same | PASS |
| BT | Inactive new owner rejected | same | PASS |
| BU | Unauthorized new owner rejected | same | PASS |
| BV | CLOSED reassignment rejected | same | PASS |
| BW | Previous/new owner preserved | same | PASS |
| BX | Multiple reassignment rows | same | PASS |
| BY | FUP unchanged after reassign | same | PASS |
| BZ | Finance unchanged after reassign | same | PASS |
| CA | Assignment history fail rolls back reassign | `test_ca_cb_reassignment_rollback` | PASS |
| CB | Audit fail rolls back reassign | same | PASS |
| CC | Stale reassignment rejected | `test_cc_stale_reassignment` | PASS |
| CD | Owner metadata update | `test_cd_to_cp_metadata_updates` | PASS |
| CE | Management metadata update | same | PASS |
| CF | Non-owner Counsellor update rejected | same | PASS |
| CG | Non-owner Accountant update rejected | same | PASS |
| CH | CLOSED metadata update rejected | same | PASS |
| CI | Forged lifecycle ignored/rejected | service only updates priority/date | PASS |
| CJ | Forged admission change rejected | no admission field on update form | PASS |
| CK | Forged owner via metadata rejected | no owner field on update form | PASS |
| CL | Priority change event | same / EF | PASS |
| CM | Next-date change event | same / EG | PASS |
| CN | Past-date update requires reason | same / EI | PASS |
| CO | Unchanged overdue date no new reason | same / EK | PASS |
| CP | No-op update no change event | same / EJ | PASS |
| CQ | Inactive owner detected | `test_cq_to_cv_inactive_owner` | PASS |
| CR | Inactive owner ref preserved | same | PASS |
| CS | History preserved after deactivation | same | PASS |
| CT | No automatic reassignment | same | PASS |
| CU | Management reassigns inactive owner | same + E2E C | PASS |
| CV | Warning clears after reassign | same + browser | PASS |
| CW | Unauthorized URL rejected | `test_cw_cx_cy_security_views` | PASS |
| CX | Unauthorized POST rejected | same | PASS |
| CY | CSRF protection | same | PASS |
| CZ | Existing finance permissions unchanged | `test_cz_finance_permissions_unchanged` | PASS |
| DA | Create does not alter agreed fee | `test_da_to_dq_financial_non_interference` | PASS |
| DB | Does not alter valid paid | same | PASS |
| DC | Does not alter outstanding | same | PASS |
| DD | Does not create payments | same | PASS |
| DE | Does not create receipts | same | PASS |
| DF | Does not create allocations | same | PASS |
| DG | Reassign does not alter finance | same | PASS |
| DH | Payment collection regression | `test_dh_to_dm_payment_regression_spot` + full suite | PASS |
| DI | Payment reversal regression | full suite | PASS |
| DJ | Fee-change approval regression | full suite | PASS |
| DK | Receipt issuance regression | full suite | PASS |
| DL | Receipt VOID regression | full suite | PASS |
| DM | Installment allocation regression | full suite | PASS |
| DN | Reconciliation regression | full suite | PASS |
| DO | Stale-draft regression | full suite | PASS |
| DP | Fee Dues aggregation correct | fee dues tests + full suite | PASS |
| DQ | No auto FU on payment | `test_da_to_dq` / DR | PASS |
| DR | No auto closure yet | `test_dr_to_dz_scope_and_gates` | PASS |
| DS | No auto reopen yet | same | PASS |
| DT | No payment promise UI/service | same | PASS |
| DU | No closure workflow | same | PASS |
| DV | No full FU workspace | same | PASS |
| DW | No global dashboard FU KPIs | same | PASS |
| DX | No unauthorized migration | `makemigrations --check` | PASS |
| DY | Activation blocked | same + settings | PASS |
| DZ | Live MOT blocked | same + base defaults | PASS |
| EA | Seven-width responsive | screenshots + `browser-results.json` | PASS |
| EB | No production DB access | verification runners | PASS |
| EC | No unauthorized scope expansion | git scope | PASS |
| ED | Past-date create → change event | `test_ed_to_ey_change_event_types` | PASS |
| EE | Past create missing reason rejected | same / BH | PASS |
| EF | Priority-only update evidence | same | PASS |
| EG | Next-date-only update evidence | same | PASS |
| EH | Combined priority+date update | same | PASS |
| EI | Past-date update reason preserved | same | PASS |
| EJ | Unchanged metadata no event | same | PASS |
| EK | Naturally overdue unchanged date no reason | same | PASS |
| EL | Change-event fail rolls back create+sequence | E2E F / AW–AX | PASS |
| EM | Change-event fail rolls back metadata | E2E F | PASS |
| EN | Audit fail rolls back change-event | E2E F | PASS |
| EO | Prior events preserved | `test_ed_to_ey` | PASS |
| EP | Unauthorized cannot create/modify events | service/admin only | PASS |
| EQ | Admin cannot edit/delete events | admin_add/delete False | PASS |
| ER | Stale metadata rejected | `test_cd_to_cp` | PASS |
| ES | Same-value round-trip stale rejected | same | PASS |
| ET | Metadata ≠ communication interaction | same | PASS |
| EU | Assignment history independent of metadata | same | PASS |
| EV | Fresh migration 0011 | `migration-fresh-0011.json` | PASS |
| EW | Upgrade 0011 preserves records | `migration-upgrade-0011.json` | PASS |
| EX | No fabricated change events on migrate | same | PASS |
| EY | Financial balances/receipt seq unchanged | upgrade JSON | PASS |
| EZ | Full automated regression | 575 passed | PASS |

### E2E A–F

| Scenario | Test | Result |
| --- | --- | --- |
| A Create + duplicate | `test_e2e_a_counsellor_create_and_duplicate` | PASS |
| B Reassign + owner update | `test_e2e_b_manager_reassign_and_owner_update` | PASS |
| C Inactive owner | `test_e2e_c_inactive_owner_director_reassign` | PASS |
| D Past date | `test_e2e_d_past_date_reason` | PASS |
| E Settlement before submit | `test_e2e_e_settlement_before_submit_rejects` | PASS |
| F Rollback | `test_e2e_f_rollback_on_audit_and_change_event_failure` | PASS |
