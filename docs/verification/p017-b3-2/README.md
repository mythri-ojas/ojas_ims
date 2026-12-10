# P017-B3.2A — Fee follow-up creation, assignment & change history acceptance

## 1. Verification date

- Implementation: 4 December 2026 (P017-B3.2)
- Acceptance: 4 December 2026 (P017-B3.2A)

## 2. Previous checkpoint (B3.1A)

- Branch: `feature_1`
- HEAD at acceptance start: `c9af986723bd3a4add55879752a3ed3d4d8bf032`
- Message: `feat(finance): establish fee follow-up database foundation and historical audit models`
- Evidence: `docs/verification/p017-b3-1/`
- Foundation ACCEPTED; A–BR PASS; fresh/upgrade `0010` PASS; suite **546 passed**
- Operational activation: BLOCKED
- Live MOT: BLOCKED

## 3. Decisions FC01–FC05 / C42

| ID | Decision | Result |
| --- | --- | --- |
| FC01 | Non-management self-assign only; management may select eligible owners | PASS |
| FC02 | Reject create when outstanding = 0 | PASS |
| FC03 | Past next date requires reason + `FeeFollowUpChangeEvent` | PASS |
| FC04 | Reassignment requires reason + stale assignment-history protection | PASS |
| FC05 | Inactive owner flagged dynamically; ownership preserved until reassignment | PASS |

**Migration:** `apps/finance/migrations/0011_fee_followup_change_event.py` (depends on `0010`).

### Fresh / upgrade

- `migration-fresh-0011.json` — table present; operational change events **0**
- `migration-upgrade-*.json` — core finance counts preserved; fabricated change events **0**; agreed 15000 / paid 5000 / outstanding 10000

## 4. Inventory

- Services: `apps/finance/fee_followups.py`
- Forms: Create / Reassign / Update
- Views/URLs: create, detail, update, reassign
- Fee Dues + admission detail entry points
- Admin: read-only change events

## 5. A–EZ matrix (156 scenarios)

Complete matrix: [`acceptance-matrix-a-ez.md`](acceptance-matrix-a-ez.md).

Primary automated module: `test_fee_followup_operations.py` (**29** tests) + full suite regression.

## 6. Automated results (B3.2A re-run)

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped | Duration |
| --- | --- | --- | --- | --- | --- |
| Full project (B3.2A) | **575** | **575** | 0 | 0 | ~32s |
| B3.1A baseline | 546 | — | — | — | — |
| Operations module | 29 | 29 | 0 | 0 | — |

Backend: SQLite `:memory:`. Fee Dues representative query budget: **67**.

## 7. Seven-width browser

- Widths: 320, 375, 390, 768, 1024, 1440, 1920
- Screenshots: **42** under `screenshots/` (6 pages × 7 widths)
- Overflow failures: **0** (`browser-results.json`)
- Inspected: Fee Dues 320, create counsellor 375, create manager 1024, detail 1024 (inactive banner), update 390, reassign 768 (inactive warning)

## 8. Production safety

- Receipt base: ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False
- Activation fail-closed
- Live MOT blocked
- Neon / production / `.env` not accessed
- PostgreSQL concurrency: plan only (`postgresql-concurrency-plan.md`)

## 9. Cleanup

Disposable `%TEMP%/ojas_b32_*` removed; no preview server left running.

## 10. Decision

**P017-B3.2A ACCEPTED.** Local Git checkpoint authorized. Do not start P017-B3.3 until explicit approval. Do not push, merge, or deploy from this task.
