# P017-B2A — Final installment management acceptance & activation readiness

## 1. Verification date

- 3 December 2026 (P017-B2A consolidated acceptance)

## 2. Previous checkpoint

- Branch: `feature_1`
- Previous B2.5A commit: `e7b58c8994232909c88b05d3edc462189d6d7dce`
- Message: `feat(finance): implement installment balances overdue aging and fee dues classification`
- Working tree was clean; ahead of `origin/feature_1` by 5 before this checkpoint
- B2.5A evidence: `docs/verification/p017-b2-5/` (A–CO matrix, 519 passed, seven-width CM, migration 0009)

## 3. Scope

Consolidated acceptance of P017-A through P017-B2.5 installment subsystem.

**Not in scope / not started:** P017-B3 fee follow-ups; P017-B4 dashboard dues KPIs; operational ACTIVE enablement; live MOT issuance.

## 4. Receipt / database safety

| Setting | `config.settings.base` | `config.settings.test` |
| --- | --- | --- |
| `RECEIPT_ISSUANCE_ENABLED` | False | False (overridden True only in isolated receipt tests) |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | False | False |
| `RECEIPT_VOID_INTEGRATION_READY` | True | False (tests override where needed) |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` | False | True |

Neon / production / `.env` **not** accessed. Disposable SQLite under `%TEMP%/ojas_b2a_mig` removed after verification.

## 5. Migration 0006–0009

| File | Purpose |
| --- | --- |
| `0006_fee_schedule_foundation` | FeeSchedule / FeeInstallment |
| `0007_fee_schedule_baseline_and_payment_allocation` | Baseline identity + PaymentAllocation |
| `0008_fee_schedule_review_event_and_activation_snapshots` | Review events + activation snapshots |
| `0009_fee_schedule_draft_basis_watermarks` | Stale-draft FCR/review/payment frontiers |

Evidence:

- Fresh: `migration-fresh-0006-0009.json` (all finance migrations applied; system check OK)
- Sequential upgrade `0005→0006→0007→0008→0009`: `migration-sequential-0006-0009.json`
- Admissions/payments preserved; new tables empty (no fabricated baselines/allocations/reviews)
- Legacy draft with NULL FCR/review watermarks: `draft_is_stale=true`
- Runner: `_mig_0006_0009_runner.py`

## 6. Automated results

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped | Duration |
| --- | --- | --- | --- | --- | --- |
| Full project (B2A) | 528 | 528 | 0 | 0 | ~33s |
| Prior B2.5A | 519 | 519 | 0 | 0 | — |
| New B2A module | 9 | 9 | 0 | 0 | `test_p017_b2a_acceptance.py` |

Backend: SQLite `:memory:` (`config.settings.test`). Fee Dues query budget (5 admissions): **66** (unchanged from B2.5A).

## 7. E2E scenarios A–F

| ID | Requirement | Test | Result |
| --- | --- | --- | --- |
| A | Draft → synthetic activate → collect → date-sensitive dues | `test_scenario_a_normal_lifecycle_through_due_today` | PASS |
| B | Reverse → review → replacement → settle to Fully Paid | `test_scenario_b_reversal_replacement_to_fully_paid` | PASS |
| C | Baseline reversal preserves identity; no invented allocations | `test_scenario_c_baseline_reversal` | PASS |
| D | Fee up/down to zero + empty replacement + reopen | `test_scenario_d_fee_changes_and_empty_replacement` | PASS |
| E | Identical-final-state stale; synthetic activation rejected | `test_scenario_e_stale_draft_identical_final_state` | PASS |
| F | Portfolio identity 21000 + review visibility | `test_scenario_f_portfolio_aggregation` | PASS |
| Guard | Public activate / view / synthetic-without-flag blocked | `test_activation_guard_public_and_view` | PASS |
| Date | Asia/Kolkata UTC boundary | `test_business_date_kolkata_boundary` | PASS |
| Receipt | Issuance + VOID + idempotent retry | `test_receipt_void_on_reversal_during_lifecycle` | PASS |

Supporting phase evidence remains under `p017-b2-2/` … `p017-b2-5/`.

## 8. Activation readiness decision

| Conclusion | Status |
| --- | --- |
| Installment functional acceptance | **PASS** |
| Local technical acceptance | **PASS** |
| PostgreSQL concurrency acceptance | **NOT EXECUTED** (release blocker) |
| Operational activation authorization | **NOT GRANTED** |
| Operational activation gate | **BLOCKED** (`schedule_activation_is_ready()` → False) |
| Live receipt issuance | **BLOCKED** |

See `operational-readiness.md` and `postgresql-concurrency-plan.md`.

## 9. Browser evidence

No shared template/CSS/JS changes in B2A (acceptance-only). Reused verified evidence:

- Fee Dues / overdue / admission / schedule / aging: `docs/verification/p017-b2-5/` (seven widths; overflow 0)
- Review / empty replacement / revised schedule: `docs/verification/p017-b2-4/`
- Draft configure form: `docs/verification/p017-b2-2/`

Fresh browser screenshots not required for unchanged pages. Interaction coverage for blocked activate + lifecycle paths is automated in `test_p017_b2a_acceptance.py`.

## 10. Traceability

See `requirement-traceability.md`.

## 11. Cleanup

- Disposable `%TEMP%/ojas_b2a_mig` removed after verification
- No preview runserver left running for B2A
- Reusable tests + this evidence pack retained

## 12. Final acceptance decision

**P017-B2 development ACCEPTED** in the isolated verified environment.

Operational ACTIVE activation and live MOT issuance remain **blocked**. P017-B3 / P017-B4 not started. No push / merge / deploy.
