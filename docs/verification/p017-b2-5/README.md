# P017-B2.5 / B2.5A verification evidence (synthetic only)

## 1. Verification date

- 3 December 2026 (P017-B2.5A acceptance)

## 2. Previous checkpoint

- Branch: `feature_1`
- Approved previous HEAD: `043031699131fe940543da4c00c53d893d11b21b` (P017-B2.4A)
- Pre-commit state: dirty working tree with uncommitted B2.5 implementation; ahead of `origin/feature_1` by 4
- Prerequisite: additive `finance.0009` durable draft-basis watermarks (approved before B2.5)

## 3. Test settings / database backend

- Automated suite: `config.settings.test` → SQLite `:memory:`
- Fresh / upgrade migration: disposable SQLite under `%TEMP%/ojas_b25a_mig` (removed after verification)
- Browser CM preview: disposable SQLite + `_preview_b25` / `_preview_b25a_mig` (removed after verification)
- Neon / production: **not** accessed

## 4. Receipt safety configuration

| Setting | Runtime `base` default | `config.settings.test` | Preview |
| --- | --- | --- | --- |
| `RECEIPT_ISSUANCE_ENABLED` | False | False | False |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | False | False | False |
| `RECEIPT_VOID_INTEGRATION_READY` | True | False (tests override where needed) | True |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` | False | True | True (mig runner only) |

`.env` and live receipt activation settings were **not** modified. No live MOT allocation.

## 5. Migration 0009

File: `apps/finance/migrations/0009_fee_schedule_draft_basis_watermarks.py`

- Depends on `0008_fee_schedule_review_event_and_activation_snapshots`
- Additive: AlterField help text on `draft_basis_max_payment_id` (any-status frontier); AddField `draft_basis_max_fee_change_request_id`, `draft_basis_max_review_event_id` (nullable)
- No destructive operations; previous migrations untouched
- No mutable installment balance/status fields

### Fresh

Evidence: `migration-fresh-0009.json`

- New drafts persist watermarks (`fcr=0`, `review=0`, payment frontier when payments exist)
- Fresh draft `draft_is_stale=false` immediately after create

### Upgrade 0008 → 0009

Evidence: `migration-upgrade-pre-0009.json`, `migration-upgrade-0009.json`

- Pre-0009 draft seeded **without** FCR/review watermarks
- After upgrade: row counts preserved; watermark columns present; legacy draft FCR/review remain `NULL`
- Legacy draft `draft_is_stale=true` (fail-closed; must revise — not silently freshened)
- Agreed/paid/outstanding preserved

Runner (synthetic only): `_mig_verify_runner.py`

## 6. Enhanced stale-draft protection

`draft_is_stale()` checks:

1. Agreed / valid paid / outstanding snapshots
2. Any payment PK > `draft_basis_max_payment_id` (POSTED or later REVERSED)
3. POSTED sum under frontier vs draft valid paid
4. Max APPROVED `FeeChangeRequest` PK > watermark
5. Max `FeeScheduleReviewEvent` PK > watermark
6. **NULL FCR or review watermark → stale** (legacy fail-closed)

Verified scenarios: new payment; reverse; fee up; fee down; fee up→down to original; payment create→reverse; pending→rejected (not stale); pending→approved after draft (stale); fresh draft after reverse not falsely stale.

Conservative note: any later approved fee-change or review event invalidates drafts even if balances match. Pending/rejected/no-op requests do not advance the approved watermark.

## 7. Automated test commands and results

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped | Notes |
| --- | --- | --- | --- | --- | --- |
| Full project (B2.5A acceptance) | 519 | 519 | 0 | 0 | ~35–85s; +E2E six-event, portfolio A–E, frontier/legacy stale tests |
| Prior B2.5 implementation report | 515 | 515 | 0 | 0 | Before B2.5A acceptance extras |

Count delta vs 515: **+4** acceptance tests (six-event E2E, portfolio A–E, and additional frontier/legacy stale coverage already present in `test_fee_installments` / reconciliation). Backend: SQLite `:memory:`. Query budget Fee Dues list (5 admissions): **66** queries (`test_query_efficiency_no_n_plus_one_payments`).

## 8. Scenario coverage matrix A–CO

Statuses: PASS / FAIL / NOT EXECUTED / BLOCKED.

| ID | Requirement (short) | Evidence | Result |
| --- | --- | --- | --- |
| A–L | Paid/remaining/status/integrity | `FeeInstallmentCalculationTests` | PASS |
| M–Z | Due-date classification + exclusions | `FeeInstallmentCalculationTests` | PASS |
| AA–AN | Aging buckets + integrity | aging tests | PASS |
| AO–AZ | Aggregation / review / historical isolation | aggregation tests | PASS |
| BA–BT | Fee Dues cards/filters/detail | `test_ba_bt_fee_dues_workspace`, dues suite | PASS |
| BU–CF | Permissions / finance regression | dues + allocation + reconciliation | PASS |
| CG | Activation still blocked | `test_cg_activation_still_blocked` | PASS |
| CH | Stale-draft watermarks | identical-final-state + frontier + legacy NULL | PASS |
| CI–CJ | No mutable status fields / no jobs | `test_ci_no_mutable_status_fields` | PASS |
| CK | Migration consistency | `makemigrations --check` + 0009 fresh/upgrade JSON | PASS |
| CL | Query budget | dues query-count test (66) | PASS |
| CM | Seven-width browser | screenshots + `browser-ay-results.json` | PASS |
| CN | DB/receipt safety | disposable SQLite; receipts gated | PASS |
| CO | Dashboard unchanged | `test_co_dashboard_unchanged_smoke` | PASS |
| Portfolio A–E | Classification identity 21000 | `test_b25a_portfolio_aggregation_abcde` | PASS |
| E2E 1–6 | Collect/date/reverse/review/replace | `test_b25a_e2e_six_events` | PASS |

## 9. Browser CM evidence

- Widths: 320, 375, 390, 768, 1024, 1440, 1920
- Overflow failures: **0**
- Screenshots:
  - `p017-b2-5-fee-dues-{320,375,390,768,1024,1440,1920}.png`
  - `p017-b2-5-fee-dues-overdue-filter.png`
  - `p017-b2-5-admission-detail-installments.png`
  - `p017-b2-5-schedule-detail-installments.png`
  - `p017-b2-5-schedule-detail-full.png`
- Interactions: Fee Dues cards + aging, overdue filter, admission installment section, schedule detail due breakdown, Activate disabled
- Review-required / zero-outstanding review: covered in Fee Dues workspace region + automated tests

## 10. OD01–OD22

Recorded as **C39** in `docs/DECISION_LOG.md`. Operational ACTIVE remains fail-closed (**OD22**). Global dashboard dues KPIs deferred (**OD21**).

## 11. Remaining limitations / out of scope

- Operational ACTIVE activation blocked until P017-B2A
- Fee follow-ups (B3) and dashboard dues KPIs (B4) not started
- PostgreSQL concurrency not verified under SQLite
- External MOT register / live receipt cutover unresolved
- Disposable preview DBs and settings packages removed after verification

## 12. Activation restriction

`schedule_activation_is_ready()` remains False. Synthetic `allow_synthetic_verification=True` is test-only and not exposed to views.

## 13. Cleanup

- Preview `runserver` processes on 8765/8782/8788 stopped
- Disposable `%TEMP%/ojas_b25*` / preview SQLite removed
- Polluted shell `DJANGO_SETTINGS_MODULE=_preview_b25a_mig.*` cleared back to `config.settings.test`
- Temporary preview pycache removed; reusable tests + screenshots + this README retained

## 14. Final acceptance decision

**P017-B2.5A ACCEPTED** for local Git checkpoint on `feature_1`.

Mandatory gates: OD01–OD22, enhanced stale-draft + fee-change frontier, legacy NULL fail-closed, migration 0009 fresh/upgrade, portfolio A–E, six E2E events, A–CO matrix, permissions, receipt regression, activation blocked, seven-width CM, documentation, full suite **519 passed**.

**Not started / still blocked:** P017-B2A, P017-B3, P017-B4, operational ACTIVE activation, live MOT issuance, push/merge/deploy.
