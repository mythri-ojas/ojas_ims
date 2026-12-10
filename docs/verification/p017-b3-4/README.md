# P017-B3.4 / B3.4A — Closure, automatic settlement & reopened outstanding acceptance

## 1. Verification date

- Implementation: 4 December 2026 (P017-B3.4)
- Acceptance: 4 December 2026 (P017-B3.4A)

## 2. Previous checkpoint (B3.3A)

| Item | Value |
| --- | --- |
| Branch | `feature_1` |
| HEAD at acceptance start | `d783f03948d9f46695b89d81730018ceaf664c97` |
| Message | `feat(finance): implement audited fee follow-up interactions and payment promise management` |
| Evidence | `docs/verification/p017-b3-3/` |
| Suite baseline | **594 passed** |

## 3. Schema approval & migration inventory

Reviewed inventory approved with **TC01–TC07**, **CL01–CL23**, **SR01–SR04**.

| Item | Actual |
| --- | --- |
| Filename | `apps/finance/migrations/0013_fee_followup_closure_reopen_lifecycle.py` |
| Dependency | `("finance", "0012_fee_followup_promise_baseline_and_corrections")` |
| AddField | **22** |
| AlterField | **2** |
| AddIndex | **6** |
| CreateModel | **0** |
| RunPython / data migration | **0** |
| New financial event model | **None** |
| Earlier migrations 0010–0012 | Unchanged |
| Migration 0014 | Not introduced |
| Deviations | **None** |

## 4. Fresh / upgrade migrations

| Evidence | Result |
| --- | --- |
| `migration-fresh-0013.json` | **PASS** |
| `migration-upgrade-pre-0013.json` / `migration-upgrade-0013.json` | **PASS** — legacy CLOSED without snapshots valid; no fabricated lifecycle rows; sequences preserved |

## 5. CL / SR / TC acceptance

| Set | Result |
| --- | --- |
| CL01–CL23 | PASS (services + matrix + E2E) |
| SR01–SR04 | PASS (FCR eligibility + direct fee gates under admission lock) |
| TC01–TC07 | PASS (`test_fee_followup_lifecycle_tc.py` + model constraints) |

Durable identities: `PAY:` / `PAY_REV:` / `FEE_CHG:` / `FEE_INC:`.  
Durable evidence = domain rows; `emit_fee_followup_audit` is log-only (TC06 / B19).

## 6. Acceptance matrices & E2E

- A–JZ (286): [`acceptance-matrix-a-jz.md`](acceptance-matrix-a-jz.md)
- TC01–TC07 numbered regressions: `test_fee_followup_lifecycle_tc.py`
- E2E A–N: `test_fee_followup_lifecycle.py`
- Mandatory §11 financial chain: `test_b34a_mandatory_financial_chain_a_to_i` **PASS**

## 7. Automated regression (B3.4A)

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped |
| --- | --- | --- | --- | --- |
| Full project (B3.4A) | **655** | **655** | 0 | 0 |
| B3.3A baseline | 594 | — | — | — |
| Net new tests | **61** | — | — | — |

Backend: SQLite `:memory:`. System check: OK. Migration check: no further changes.

## 8. Seven-width browser

| Item | Result |
| --- | --- |
| Widths | 320, 375, 390, 768, 1024, 1440, 1920 |
| Pages | 14 |
| Screenshots | **98** under `screenshots/` |
| Overflow failures | **0** |
| Console errors | **0** |
| Workflows | request/reject/self-approval/withdraw/approve/resolve/unauth — OK |
| Evidence | `browser-results.json` |

## 9. Explicit limitations

| Limitation | Status |
| --- | --- |
| PostgreSQL concurrency | Plan only — release blocker |
| Settlement fulfillment timing | May be unavailable |
| B19/P021 | Raw SQL / `QuerySet.update` bypass; log-only audit helper |
| Legacy CLOSED snapshots | Incomplete allowed (CL22) |
| B3.5 workspace | Not implemented |

## 10. Production safety

Base defaults: ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False  
Activation BLOCKED · Live MOT BLOCKED · Neon/.env untouched · preview DBs removed after runs

## 11. Cleanup

Disposable `%TEMP%/ojas_b34_*` preview/migration DBs removed; preview servers terminated.

## 12. Decision

**P017-B3.4 / B3.4A ACCEPTED** for Release 1 development (not production readiness). Local Git checkpoint authorized. Do not start P017-B3.5 until explicit approval. Do not push, merge, or deploy from this task.
