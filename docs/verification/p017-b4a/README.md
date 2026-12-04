# P017-B4A — Final Consolidated Fee Dues Acceptance

## 1. Executive acceptance summary

**P017-B4A ACCEPTED.**  
**P017-B4 ACCEPTED.**  
**P017 Fee Dues & Follow-up Management COMPLETE for Release 1 development.**

Uncontrolled per-admission SQL growth on the Operations Dashboard was identified and corrected in the shared installment due helper (no schema change, no approximate finances). Full regression **690 passed**. Browser **56 / 0 overflow**. Local Git checkpoint authorized under this task. **Not production ready.**

## 2. Starting Git checkpoint

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD at B4A start | `d44182950d30786fd1f9a51aa3f79f0f4b109e04` |
| Message | `feat(finance): complete unified fee dues and follow-up management workspace` |
| Working tree | Dirty with B4 + B4A performance correction |
| Ahead of origin | 3 |
| B3A suite | **677 passed** |
| B4 suite (pre-B4A) | **689 passed** |

## 3. Consolidated decision traceability

All applicable decision sets verified against repository documentation and prior evidence packs:

FD01–FD11 · installment/schedule · RC01–RC16 · OD01–OD22 · FU01–FU12 · FC01–FC05 · FP01–FP12 · CL01–CL23 · SR01–SR04 · TC01–TC07 · WS01–WS12 · **DB01–DB12 (C47)**.

Final acceptance identifier: **C48** (verification/acceptance; no new business rules).

Evidence packs: `p017-b1` … `p017-b2a`, `p017-b3-1` … `p017-b3a`, `p017-b4`, this pack.

## 4. Schema verification

| Check | Result |
| --- | --- |
| Latest finance migration | `0013_fee_followup_closure_reopen_lifecycle` |
| Migration 0014 | **Absent** |
| `manage.py check --settings=config.settings.test` | OK |
| `makemigrations --check --dry-run` | No changes |
| New models/fields/indexes | **None** |

## 5. ORM root-cause investigation

### Symptom (B4 report)

| N | Dashboard queries |
| --- | --- |
| 0 | 22 |
| 10 | 73 |
| 100 | 523 |
| 500 | 2523 |

≈ **5 SQL queries per admission**.

### Fingerprints (N=20 before): **175 queries**

Dominant repeated SQL:

1. Per-admission `FeeSchedule` select (~33)
2. `SUM(Payment.amount)` via `admission_financial_summary` (~24)
3. Payment EXISTS (~24)
4. `SUM(PaymentAllocation)` in `build_reconciliation_summary` (~24)
5. Installment / remaining / review-event counts (~15–12)

### Call sites

- `build_admission_due_breakdown` → always called `build_reconciliation_summary`
- Reconciliation re-queried payments even when annotated outstanding existed
- `schedule=None` after prefetch still re-ran `current_operational_schedule`
- Review-required pass called `build_admission_due_breakdown` without prefetch

Evidence: [`orm-fingerprints-before.json`](orm-fingerprints-before.json)

## 6. Performance corrections (authorized, no schema)

In `apps/finance/fee_installments.py`:

1. Derive recon display fields from installment financial views (no recon SQL path).
2. Prefer annotated / caller financial summaries over `admission_financial_summary`.
3. Sentinel for resolved `schedule=None` to avoid duplicate schedule lookups.
4. Review-required remainder uses `attach_due_breakdowns` bulk prefetch; reuse pending review breakdowns.

No new migration, cache, approximate totals, or duplicate financial engine.

## 7. Before / after measurements

| N | Before (dashboard) | After (dashboard) | Portfolio after |
| --- | --- | --- | --- |
| 0 | 22 | **22** | 2 |
| 10 | 73 | **25** | 5 |
| 100 | 523 | **25** | 5 |
| 500 | 2523 | **25** | 5 |
| 1000 | — | **25** | 5 |

Fingerprint N=20 after: **25** queries ([`orm-fingerprints-after.json`](orm-fingerprints-after.json)).  
Full after dataset: [`orm-measurements-after.json`](orm-measurements-after.json).

Fee Dues list fixture budget: **71 → 21** (`test_fee_dues.py`).

SQLite timings are not PostgreSQL production benchmarks.

## 8–15. Domain acceptance

Outstanding, installments (activation **BLOCKED**), creation/assignment, interactions/promises (exact FP), closure/reopen (SR/TC), WS01–WS12 workspace, DB01–DB12 dashboard — **PASS** via prior packs + B4/B4A regressions. Distribution reconciles on pending population. Action Due filter matches KPI. Permissions omit unauthorized sections (not fabricated zeros). Asia/Kolkata as-of preserved.

## 16–21. E2E / lifecycle / matrices

| Set | Result |
| --- | --- |
| B4 E2E A–J | PASS |
| B3A E2E A–F | PASS (prior + no semantic regression) |
| Consolidated financial lifecycle | Covered by B3A scenario A + B4 E/D |
| Original B4 matrix 118 | PASS |
| OPT01–OPT25 | PASS (uncontrolled per-admission growth eliminated) |

## 22. Full regression

| Metric | Value |
| --- | --- |
| B3A baseline | 677 |
| B4 baseline | 689 |
| B4A final | **690 passed** (+1 OPT25 scale test) |
| Failed / skipped | 0 |
| Schema drift | None |

## 23. Browser

Re-ran dashboard Playwright after optimization: **8 × 7 = 56**, overflow **0**, navigation OK. Screenshots under `docs/verification/p017-b4/screenshots/` (refreshed).

## 24–27. Docs / safety / limitations / cleanup

C47 verified; **C48** records B4A acceptance. Status/roadmap/specs updated. Receipt ISSUANCE/EXTERNAL/SYNTHETIC **False**, VOID_READY **True**. Activation/MOT **BLOCKED**. Neon/.env untouched.

Remaining release blockers unchanged: PostgreSQL concurrency, B19/P021, MOT register, physical reconciliation, activation approval, financial UAT, deploy approval, export deferred, settlement timing limitation.

Preview/temp DBs removed.

## 28. Git checkpoint

Created only after gates passed — see final report for hash/message.

## 29. Decision

**ACCEPT** P017-B4 + P017-B4A. Mark P017 complete for Release 1 development. Do not claim production readiness. Do not start P018 until authorized.
