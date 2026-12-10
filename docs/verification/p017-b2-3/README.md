# P017-B2.3 / B2.3A verification evidence (synthetic only)

## Checkpoint context

- Branch: `feature_1`
- Prior accepted HEAD: `6c2b0fc` (P017-B2.2A)
- Parent B2.1A: `324e269`
- Pre-checkpoint: `feature_1...origin/feature_1 [ahead 2]`; B2.3 uncommitted
- B2.3A: local checkpoint authorized after mandatory acceptance; **not pushed**

## Database / receipt gates (verified)

- Engine: SQLite (isolated `:memory:` for suite; disposable temp files for upgrade/fresh)
- Neon: **not** accessed
- Runtime defaults: `RECEIPT_ISSUANCE_ENABLED=False`, `RECEIPT_EXTERNAL_REGISTER_VERIFIED=False`, `RECEIPT_VOID_INTEGRATION_READY=True`, `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False`
- Test settings: ISSUANCE False; EXTERNAL False; VOID_READY False (VOID tests override True); SYNTHETIC True
- `.env` / settings files: unchanged for this phase

## Commands

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py test apps.finance.tests.test_fee_allocation --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py test --settings=config.settings.test
```

## Results (B2.3A acceptance re-run)

| Suite | Discovered | Passed | Failed | Skipped | Duration |
| --- | --- | --- | --- | --- | --- |
| P017-B2.2A baseline | 421 | 421 | 0 | 0 | (prior) |
| `test_fee_allocation` | 35 | 35 | 0 | 0 | ~3.2s |
| Full regression | 456 | 456 | 0 | 0 | ~59.7s |

Backend: SQLite `:memory:` via `config.settings.test`.

## Migration

- Additive: `finance.0007_fee_schedule_baseline_and_payment_allocation` (depends on `0006_fee_schedule_foundation`)
- Fresh migrate: tables `finance_feeschedulebaselinepayment` + `finance_paymentallocation` with FKs, unique constraints, amount/reversal checks
- Upgrade `0006→0007`: existing Payment / FeeSchedule / FeeInstallment preserved; new tables empty (no backfill)
- Disposable temp DBs removed after verification

## Acceptance coverage

Scenarios **A–AH**, end-to-end FIFO + unscheduled + idempotent retry, and receipt regression without schedule covered by `apps/finance/tests/test_fee_allocation.py`.

Operational ACTIVE activation remains fail-closed (`schedule_activation_is_ready()` → False).

## UI / responsive

No new operational allocation UI in B2.3. Targeted confirmation: backend-only phase; full seven-width (320–1920) re-verification not required. Prior draft-schedule evidence remains under `docs/verification/p017-b2-2/`.

## Cleanup

Disposable upgrade/fresh SQLite files removed. No preview server started for B2.3. No real student/financial data.
