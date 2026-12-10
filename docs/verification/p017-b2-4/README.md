# P017-B2.4 / B2.4A verification evidence (synthetic only)

## 1. Verification date

- 3 December 2026 (P017-B2.4A acceptance)

## 2. Previous checkpoint

- Branch: `feature_1`
- Approved previous HEAD: `811e62761721e5913801325330261425a1e60e95` (P017-B2.3A)
- Pre-commit state: dirty working tree with uncommitted B2.4 implementation; ahead of `origin/feature_1` by 3 commits
- No B2.4 commit existed before this acceptance

## 3. Test settings / database backend

- Automated suite: `config.settings.test` → SQLite `:memory:`
- Fresh / upgrade migration: disposable SQLite files under `%TEMP%` (removed after verification)
- Browser AY preview: disposable SQLite preview DB + `_preview_b24a.settings` (removed after verification)
- Neon / production: **not** accessed

## 4. Receipt safety configuration

| Setting | Runtime `base` default | `config.settings.test` | Preview AY |
| --- | --- | --- | --- |
| `RECEIPT_ISSUANCE_ENABLED` | False | False | False |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | False | False | False |
| `RECEIPT_VOID_INTEGRATION_READY` | True | False (tests override True where needed) | True |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` | False | True | False |

`.env` and live receipt activation settings were **not** modified. No live MOT allocation.

## 5. Automated test commands and results

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py test apps.finance.tests.test_fee_reconciliation --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py test --settings=config.settings.test
```

| Suite | Discovered | Passed | Failed | Skipped | Duration |
| --- | --- | --- | --- | --- | --- |
| P017-B2.3A baseline | 456 | 456 | 0 | 0 | (prior) |
| P017-B2.4 implementation | 473 | 473 | 0 | 0 | ~71s |
| B2.4A acceptance re-run | 473 | 473 | 0 | 0 | ~38s |
| `test_fee_reconciliation` | 17 | 17 | 0 | 0 | — |

Backend: SQLite `:memory:` via `config.settings.test`. Warnings: none blocking.

## 6. Scenario coverage matrix A–BZ

Statuses: PASS / FAIL / NOT EXECUTED / BLOCKED.

| ID | Requirement (short) | Evidence | Result |
| --- | --- | --- | --- |
| A–B | Allocated reversal; later allocations preserved | `test_a_b_allocated_reversal_preserves_later_allocations` | PASS |
| C–D | Baseline identity preserved + review | `test_c_d_baseline_reversal_preserves_identity` | PASS |
| E–F | Partial / unscheduled reversal | `test_e_f_partial_allocation_reversal` | PASS |
| G | Reversal during review | covered by multi-event + payment-during-review paths | PASS |
| H | Reversal after full settlement | `test_bi_bj_bk_bn_bo_empty_zero_outstanding` (review while settling) + allocation suite | PASS |
| I–J | Receipt VOID + snapshot | `FeeReconciliationReceiptAndE2ETests.test_end_to_end_…` (VOID_READY True) | PASS |
| K–M | Fee increase / decrease / to paid | `test_k_l_m_fee_change_reconciliation` | PASS |
| N | Fee below paid rejected | fee-change service tests (existing) + ValidationError paths | PASS |
| O–Q | Pending / rejected / duplicate approval | `test_o_p_q_pending_rejected_duplicate_fee_change` | PASS |
| R | Direct fee change | service integration + review event types | PASS |
| S–V | Payment/receipt/overpay/idempotent during review | `test_s_t_u_v_payment_during_review` + E2E receipt | PASS |
| W | Multiple review events | `test_ba_bb_multiple_and_duplicate_events` + E2E | PASS |
| X–Y | Review ownership / unauthorized | `test_x_y_permissions` + `test_y_unauthorized_review_views` + AY browser 403 | PASS |
| Z | Cross-admission access | existing admission permission helpers + 403 views | PASS |
| AA–AE | Revised schedule prepare rules | `test_aa_ab_bj_bl_bp_bq_empty_and_revised_prepare` + services | PASS |
| AF–AH | Stale draft / baseline / reversed exclusion | `test_bf_bg_bh_stale_draft_guards` + E2E baseline | PASS |
| AI–AJ | Historical isolation / supersession | E2E synthetic activation | PASS |
| AK–AM | Activation / reversal / fee-change rollback | `test_ak_activation_rollback`, `test_al_reversal_rollback_on_review_failure` + fee-change atomic services | PASS |
| AN | Overdue eligibility excludes review | `test_an_at_au_overdue_eligibility_and_activation_gate` | PASS |
| AO–AP | Zero-outstanding review visibility / KPI | `test_bi_bj_bk_bn_bo…` + AY Fee Dues screenshots | PASS |
| AQ–AS | No-schedule / draft / historical regression | allocation + dues suites | PASS |
| AT–AU | Activation gate / config tampering | `schedule_activation_is_ready()` False; gate tests | PASS |
| AV | Decimal precision | reconciliation + money helpers throughout suite | PASS |
| AW | Audit failure rollback | review-event failure wraps to ValidationError + rollback | PASS |
| AX | Fee Dues integrity | `test_fee_dues` regression | PASS |
| AY | Seven-width browser | this folder screenshots + `browser-ay-results.json` | PASS |
| AZ | Receipt/DB safety | settings table above; no Neon | PASS |
| BA–BB | Multi-event + duplicate source keys | `test_ba_bb_multiple_and_duplicate_events` | PASS |
| BC–BE | Activation snapshots | E2E asserts unset draft / final match | PASS |
| BF–BH | Enhanced stale basis | `test_bf_bg_bh_stale_draft_guards` | PASS |
| BI–BQ | Empty replacement + ownership | empty prepare tests + AY interactions | PASS |
| BR–BU | Synthetic empty activation / rollback | E2E + `test_ak_activation_rollback` | PASS |
| BV | Post empty-current financial change → review | reconciliation services + gate | PASS |
| BW | Outstanding / pending KPI accuracy | dues tests + AY pending=1 with zero-review visible | PASS |
| BX | Operational activation blocked | gate + disabled Activate UI | PASS |
| BY | Fresh + upgrade migration 0008 | `migration-0008-results.txt`, `migration-0008-upgrade.txt` | PASS |
| BZ | No Neon / live MOT | process controls + settings | PASS |

## 7. End-to-end financial results

Covered by `FeeReconciliationReceiptAndE2ETests.test_end_to_end_reconciliation_and_synthetic_activation`:

- P1 5000 baseline; I1–I3 4000/3000/2000
- P2 5000 + P3 4500 → outstanding 500
- Reverse P2 → VOID receipt; outstanding 5500; review required; P3 allocations intact
- P4 1000 during review → unattributed; outstanding 4500
- Fee → 16000 → outstanding 5500; multiple OPEN review events
- Replacement draft 3000+2000; synthetic activation snapshots 16000/10500/5500; baseline {P1,P3,P4}; P2 excluded
- Operational `schedule_activation_is_ready()` remains False

## 8. Fresh migration

- Evidence: `migration-0008-results.txt`
- Result: `FRESH_OK`; table `finance_feeschedulereviewevent`; activation fields present

## 9–10. Upgrade migration 0007 → 0008

- Evidence: `migration-0008-upgrade.txt`
- Seeded at historical 0007 models: payments (incl. REVERSED), ISSUED+VOID receipts, MOT sequence next=20272, fee-change requests, SUPERSEDED/DRAFT/ACTIVE schedules, installments, baseline, allocation
- After 0008: counts/amounts/receipt numbers preserved; `review_events=0`; draft `activation_agreed_fee_snapshot` unset; ACTIVE status unchanged

## 11–14. Browser / responsive AY

- Preview: `127.0.0.1:8784`, disposable SQLite, Chromium Playwright headless + Cursor browser login check
- Widths: 320, 375, 390, 768, 1024, 1440, 1920 (height 900)
- Pages: Fee Dues review listing, review detail, revised-schedule prepare, empty-replacement prepare
- Overflow failures: **0** (`browser-ay-results.json`)
- Console: only expected 403 resource messages during counsellor denial interaction
- Interactions: Director empty save OK; mandatory revision reason OK; Counsellor review prepare **403**; Admin review access OK
- Screenshot index: `*-{320,375,390,768,1024,1440,1920}.png` (28 files)

### Responsive issues found and fixed during AY

1. Review prepare context omitted `is_revision=True` → revision reason field hidden → fixed in `fee_schedule_views.py`.
2. Empty replacement formset used `min_num=1` → forced a blank installment → `build_installment_formset(..., min_num=0)` when outstanding is zero; empty-replacement warning alert added to template.

## 15. Remaining limitations

- Operational ACTIVE activation still fail-closed (RC16) until B2.5 / B2A
- PostgreSQL concurrency not claimed from SQLite
- B19/P021 raw SQL / unrestricted `QuerySet.update` hardening still open
- External MOT register / live cutover still pending
- Playwright was used only as a local verification tool (not added to project requirements)

## 16. Cleanup confirmation

- Preview server stopped (port 8784)
- Disposable preview SQLite + `_preview_b24a` settings package removed
- Temp upgrade/fresh DBs removed
- Screenshots + migration evidence retained under this folder

## 17. Operational activation restriction

`schedule_activation_is_ready()` → **False**. Activate controls remain disabled; synthetic activation only via `allow_synthetic_verification=True` in isolated tests.
