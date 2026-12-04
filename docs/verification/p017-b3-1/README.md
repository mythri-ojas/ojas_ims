# P017-B3.1A — Fee follow-up database foundation acceptance

## 1. Verification date

- Implementation: 3 December 2026 (P017-B3.1)
- Acceptance: 4 December 2026 (P017-B3.1A)

## 2. Previous checkpoint (P017-B2A)

- Branch: `feature_1`
- HEAD at acceptance start: `b4d51eb76e2cabd79d69d9879ccc245b91759fc7`
- Message: `test(finance): complete installment lifecycle acceptance and document activation readiness`
- Evidence: `docs/verification/p017-b2a/`
- Functional + local technical acceptance: PASS
- Migrations 0006–0009: PASS (fresh + sequential)
- Financial lifecycle / stale-draft / historical isolation: PASS
- Full suite baseline: **528 passed**
- Operational activation: BLOCKED (authorization NOT GRANTED)
- Live MOT: BLOCKED
- PostgreSQL concurrency: NOT EXECUTED (release dependency)
- P017-B3/B4 were not implemented at B2A

## 3. Architecture selected

Six finance models: `FeeFollowUp`, `FeeFollowUpInteraction`, `FeeFollowUpAssignmentHistory`, `FeeFollowUpClosureRequest`, `FeeFollowUpReopenReview`, `FeeFollowUpSequence`.

See `docs/FEE_FOLLOWUP_MANAGEMENT_SPECIFICATION.md`.

FU01–FU12: database foundation only. FU07/FU11/FU12 operational behaviour and B3.2–B3.5 services remain deferred. Not marked fully operational.

## 4. Migration

- File: `apps/finance/migrations/0010_fee_followup_foundation.py`
- Depends on `0009_fee_schedule_draft_basis_watermarks`
- Additive CreateModel + constraints + indexes only
- Migrations 0006–0009 unchanged
- No backfill; no sequence consumption; no fabricated history
- `makemigrations --check --dry-run`: No changes detected

### Fresh

`migration-fresh-0010.json` — all migrations; follow-up tables present; system check OK; zero operational follow-up / sequence rows.

### Upgrade 0009 → 0010

`migration-upgrade-pre-0010.json`, `migration-upgrade-0010.json`

| Metric | Before | After |
| --- | --- | --- |
| Admissions | 3 | 3 |
| Payments (posted/reversed) | 1 / 1 | 1 / 1 |
| Receipts / MOT sequence | 2 / 1 | 2 / 1 |
| Schedules / installments | 3 / 2 | 3 / 2 |
| Baselines / allocations | 1 / 0 | 1 / 0 |
| Fee changes / schedule reviews | 1 / 1 | 1 / 1 |
| Fee follow-ups / interactions / assignments / closures / reopens / FUP sequences | — | **0** |

Financial preservation: agreed 15000 / paid 5000 / outstanding 10000.

Runner: `_mig_0010_runner.py` (disposable SQLite under `%TEMP%`; removed after verification).

## 5. Automated results (B3.1A)

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped | Duration |
| --- | --- | --- | --- | --- | --- |
| Full project (B3.1A) | 546 | 546 | 0 | 0 | ~55s |
| Prior B2A baseline | 528 | 528 | 0 | 0 | — |
| Follow-up module | 18 | 18 | 0 | 0 | `test_fee_followup_models.py` |

Backend: SQLite `:memory:` (`config.settings.test`).

Narrow acceptance fix: freeze `fee_schedules._business_today` to scenario `AS_OF` in `test_p017_b2a_acceptance.py` so past-due draft validation stays calendar-stable (wall clock 2026-12-04 had made `AS_OF=2026-12-03` past-due).

## 6. Acceptance matrix A–BR

Complete 70-scenario matrix: [`acceptance-matrix-a-br.md`](acceptance-matrix-a-br.md).

| Cluster | Coverage | Result |
| --- | --- | --- |
| A–N | OPEN/CLOSED lifecycle, uniqueness, closure metadata | PASS |
| O–AB | Interactions, contact methods, promises | PASS |
| AC–AE | Assignment history | PASS |
| AF–AM | Closure requests | PASS |
| AN–AS | Reopen reviews + source identity | PASS |
| AT–AX | Protective delete, sequence uniqueness, no alloc on validate | PASS |
| AY–AZ | No mutable financial/promise-missed fields | PASS |
| BA–BC | No auto hooks on payment | PASS |
| BD–BH | Existing finance suites in full regression | PASS |
| BI–BK | Fresh/upgrade migration; no backfill | PASS |
| BL–BR | No routes; permissions foundation; activation/MOT blocked; no Neon | PASS |

Deferred operational guarantees documented in the matrix; not marked implemented.

## 7. Synthetic §43 scenario

`test_synthetic_database_scenario_43`: FUP-2026-0001 OPEN; two interactions including ₹3000 promise; pending closure; assignment history. Paid/outstanding unchanged (5000/10000); no receipts/allocations created by promise. Task remains OPEN while pending closure exists.

## 8. Security / safety

- Admin: read-only for all six models (`_FeeFollowUpReadOnlyAdmin`: no add/change/delete)
- Permission helpers additive; no new User roles; existing financial access not expanded
- Receipt base defaults: ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False
- Neon / production / `.env` not accessed
- Operational ACTIVE still fail-closed
- Live MOT still blocked
- B19/P021 unresolved; PostgreSQL concurrency not claimed from SQLite

## 9. Scope verification

No operational creation/numbering/assignment/interaction/closure/reopen services. No Fee Dues tabs, follow-up workspace, sidebar entries, dashboard cards, reminders, or messaging integrations. No new routes/templates.

## 10. Cleanup

- Disposable `%TEMP%/ojas_b31_mig` and temporary pytest logs removed
- Reusable tests + verification docs preserved
- No verification Python processes left running

## 11. Decision

**P017-B3.1A ACCEPTED.** Local Git checkpoint authorized. Do not start P017-B3.2 until explicit approval. Do not push, merge, or deploy from this task. Operational schedule activation remains BLOCKED. Live MOT issuance remains BLOCKED.
