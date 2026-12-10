# P017-B3.3 / B3.3A — Communication interactions & payment promise acceptance

## 1. Verification date

- Implementation: 4 December 2026 (P017-B3.3)
- Acceptance: 4 December 2026 (P017-B3.3A)

## 2. Previous checkpoint (B3.2A)

| Item | Value |
| --- | --- |
| Branch | `feature_1` |
| HEAD at acceptance start | `dbe1dd4528ca589bc15fa3671e6ba7ae0466b985` |
| Message | `feat(finance): implement transactional fee follow-up creation assignment and change history` |
| Evidence | `docs/verification/p017-b3-2/` |
| Suite baseline | **575 passed** |

## 3. Schema approval discrepancy and review outcome

**Conversation history:** A mandatory schema gate STOP preceded implementation. A detailed read-only schema proposal was returned. The user replied **`approved`**, after which migration `0012` and services were implemented.

**B3.3A posture:** That brief approval is **not** treated as a substitute for reviewing the **actual** migration/models against FP01–FP12. B3.3A inspected the real `0012` artifact.

**Review outcome:** **ACCEPTED** — actual schema matches the approved proposal scope only:

1. `FeeFollowUpPaymentPromise`
2. `FeeFollowUpPromiseBaselinePayment`
3. `FeeFollowUpInteractionCorrection`
4. `FeeFollowUpInteraction.idempotency_key`
5. Supporting constraints/indexes

No additional persistent structures. No migration `0013`. No data backfill of promises/baselines/corrections.

Decision **C43** records FP01–FP12 + this architecture after B3.3A review.

## 4. Migration 0012 inventory

| Item | Actual |
| --- | --- |
| Filename | `apps/finance/migrations/0012_fee_followup_promise_baseline_and_corrections.py` |
| Dependency | `("finance", "0011_fee_followup_change_event")` |
| Data migration | None |

### Models / fields (summary)

- **FeeFollowUpPaymentPromise:** follow_up PROTECT; source_interaction OneToOne PROTECT; lifecycle CURRENT/REPLACED/CANCELLED; promised date/amount; past_promised_date_reason; replaced_promise self-FK; replace/cancel actor+time; created_by/at; partial unique one CURRENT; amount/lifecycle checks; indexes.
- **FeeFollowUpPromiseBaselinePayment:** promise+payment PROTECT; unique (promise,payment); captured_by/at; identity only (no amount ledger).
- **FeeFollowUpInteractionCorrection:** original_interaction PROTECT; corrected method/remarks; mandatory reason; corrected_by/at; indexes.
- **Interaction.idempotency_key:** CharField(64) null unique.

## 5. Fresh / upgrade migrations

| Evidence | Result |
| --- | --- |
| `migration-fresh-0012.json` | PASS — tables present; fabricated promises/baselines/corrections = 0 |
| `migration-upgrade-pre-0012.json` / `migration-upgrade-0012.json` | PASS — core counts preserved; legacy interaction preserved with null idempotency; **not** converted to CURRENT promise; FUP sequence preserved |

## 6. FP01–FP12

Traceability in `docs/FEE_FOLLOWUP_MANAGEMENT_SPECIFICATION.md` and Decision C43. Automated coverage in `test_fee_followup_interactions.py` + matrix below.

## 7. Acceptance matrices

- Original A–HG (215): [`acceptance-matrix-a-hg.md`](acceptance-matrix-a-hg.md)
- Additional ADD-01…ADD-08: same file

## 8. E2E A–I

Covered by module tests (communication, partial/on-time/reversal/late, replace/cancel, unspecified, settlement, past/correction, rollback) plus browser workflows.

Mandatory financial example (15000/5000/10000 → promise 5000 → 2000 → 3000 → reverse → 3000 late): `test_partial_ontime_reversal_late_e2e` **PASS**. Follow-up remains OPEN.

## 9. Automated regression

```powershell
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest -q
```

| Suite | Discovered | Passed | Failed | Skipped |
| --- | --- | --- | --- | --- |
| Full project (B3.3A) | **594** | **594** | 0 | 0 |
| B3.2A baseline | 575 | — | — | — |
| Interactions module | 19 | 19 | 0 | 0 |

Backend: SQLite `:memory:`. System check: OK. Migration check: no further changes.

## 10. Seven-width browser (mandatory)

| Item | Result |
| --- | --- |
| Widths | 320, 375, 390, 768, 1024, 1440, 1920 |
| Pages | 11 (detail/history, ordinary form, promise form, partial, missed, on-time, late, replace, cancel, correction, history/promises) |
| Screenshots | **77** under `screenshots/` |
| Overflow failures | **0** |
| Console errors | **0** |
| Workflows | missing remarks, contacted PRG, missing promised date, cancel reason, cancel PRG, unauthenticated redirect — all OK |
| Evidence | `browser-results.json` |

## 11. ORM performance

`test_detail_orm_query_budget`: representative authorized detail prefetch ≤ **25** queries.

## 12. Explicit limitations

| Limitation | Status |
| --- | --- |
| PostgreSQL concurrency | Plan only — release blocker (`postgresql-concurrency-plan.md`) |
| Settlement fulfillment timing | May be **unavailable**; no fabricated dates; no new financial event ledger |
| B19/P021 | Raw SQL / `QuerySet.update` bypass remains |
| Legacy PROMISED_TO_PAY interactions | Not auto-converted to CURRENT promises |

## 13. Production safety

Base defaults: ISSUANCE False / EXTERNAL False / VOID_READY True / SYNTHETIC False  
Activation BLOCKED · Live MOT BLOCKED · Neon/.env untouched · synthetic preview DBs removed after runs

## 14. Cleanup

Disposable `%TEMP%/ojas_b33_*` preview/migration DBs removed by runners; preview server terminated.

## 15. Decision

**P017-B3.3A ACCEPTED** after schema review + mandatory gates. Local Git checkpoint authorized. Do not start P017-B3.4 until explicit approval. Do not push, merge, or deploy from this task.
