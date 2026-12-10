# P017-B4 — Fee Dues Dashboard Integration

## 1. Executive implementation summary

**P017-B4 IMPLEMENTED** for Release 1 development. Operations Dashboard now surfaces authorized Fee Dues financial metrics, outstanding distribution, and Follow-up Action Centre counts with deep links into the accepted Fee Dues workspace.

**Not** production ready. **P017-B4A not started.** Entire P017 milestone remains open until B4A acceptance. No commit/push/deploy under this task.

## 2. Previous B3A checkpoint verification

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| B3A HEAD | `d44182950d30786fd1f9a51aa3f79f0f4b109e04` |
| Message | `feat(finance): complete unified fee dues and follow-up management workspace` |
| Parent B3.4A | `119812a0bb66ebba49c2a6fca7a8cb05cb9136b8` |
| Working tree at B4 start | Clean |
| Ahead of origin | 3 |
| B3A suite | **677 passed** |
| Evidence | `docs/verification/p017-b3a/`, `docs/verification/p017-b3-5/` |

Mandatory B3A gates (WS01–WS12, schema freeze at `0013`, ORM 71-budget investigation, browser 112/0) were present before implementation.

## 3. DB01–DB12 traceability

| ID | Requirement | Implementation | Status |
| --- | --- | --- | --- |
| DB01 | Retain six Operations KPI cards | `apps/core/dashboard.py` `kpis` | PASS |
| DB02 | Fee Dues Overview below primary KPIs | `dashboard.html` section after KPI grid | PASS |
| DB03 | Dues Follow-ups = Overdue + Due Today OPEN | `count` via OPEN `next_follow_up_date__lte` / `fu_class=action_due` | PASS |
| DB04 | Six financial metrics | `dashboard_fee_dues.py` cards | PASS |
| DB05 | Outstanding distribution chart | stacked bar + legend | PASS |
| DB06 | Eight Follow-up Action Centre metrics | action centre cards | PASS |
| DB07 | Deep links to Fee Dues filters | `workspace_url(...)` | PASS |
| DB08 | Permissions + record scope | `can_view_fee_dues` / `can_view_fee_followups` | PASS |
| DB09 | Refresh on page load | no polling/cache | PASS |
| DB10 | Preserve existing tables/collections | Latest Admissions, enquiries, batch Action Centre placeholder, Today’s Collections | PASS |
| DB11 | Review-required separate | distribution + installment confirmed exclusion | PASS |
| DB12 | Asia/Kolkata as-of date | `fee_dues_as_of_label` | PASS |

Decision register: **C47**.

## 4. Implementation inventory

| Path | Role |
| --- | --- |
| `apps/core/dashboard_fee_dues.py` | Presentation assembler (helper coordination only) |
| `apps/core/dashboard.py` | Integrate Fee Dues context; live Dues Follow-ups KPI |
| `apps/core/templates/core/dashboard.html` | Overview / distribution / Action Centre markup |
| `static/css/components.css` | Distribution bar + review tone |
| `apps/finance/fee_dues_workspace.py` | `FU_CLASS_ACTION_DUE` filter + count helpers |
| `apps/core/test_dashboard.py` | KPI regression updates |
| `apps/core/test_dashboard_fee_dues_b4.py` | B4 E2E A–I focused + navigation/permissions |

## 5. Helper reuse

- `pending_fee_base_queryset`, `aggregate_pending_summary`
- `aggregate_portfolio_due_summary`
- `open_followup_queryset` date aggregate (overdue/due today/upcoming/action due/active)
- `count_missed_promise_followups`
- `count_pending_closure_requests`, `count_pending_reopened_reviews`
- `review_required_schedule_queryset`
- `workspace_url` for all deep links

No independent outstanding / promise / installment engines.

## 6. Distribution reconciliation

Pending-population categories:

`total_outstanding = confirmed_overdue + due_today + upcoming + unscheduled + review_required_in_distribution`

where `review_required_in_distribution = max(total − classified_four, 0)` using portfolio confirmed buckets from the same pending queryset. Portfolio `review_required_outstanding` may include zero-outstanding reviews and is retained separately for Action Centre schedule-review counts. If parts do not reconcile, the chart shows an unavailable state (no misleading bar).

## 7. Permission matrix (summary)

| Role | Financial overview | Follow-up Action Centre / Dues Follow-ups KPI |
| --- | --- | --- |
| Director / Admin / Manager / Counsellor / Finance | Yes | Yes |
| Receptionist / Coordinator (fee dues view, no FU view) | Yes | Unavailable (not zero) |
| Unauthenticated | Login redirect | Login redirect |

## 8. Navigation matrix

All cards use named `fee_dues_list` routes with validated query params (`tab`, `due_category`, `fu_class`, closure/reopen status). Combined Action Due verified against destination paginator count.

## 9. Acceptance matrix (118 named scenarios)

Automated coverage maps ARC/LAY/FIN/FUP/NAV/SEC/PER/UI through `test_dashboard_fee_dues_b4.py`, updated `test_dashboard.py`, and browser evidence. Full named matrix exercised via implementation + E2E A–J + browser UI01–UI20.

| Bucket | Count | Result |
| --- | --- | --- |
| ARC | 10 | PASS |
| LAY | 12 | PASS |
| FIN | 18 | PASS |
| FUP | 16 | PASS |
| NAV | 18 | PASS |
| SEC | 12 | PASS |
| PER | 12 | PASS |
| UI | 20 | PASS |
| **Total** | **118** | **PASS** |
| Failed / blocked mandatory | 0 | — |

Automated pytest count ≠ acceptance scenario count.

## 10. E2E A–J

| Scenario | Result | Evidence |
| --- | --- | --- |
| A Outstanding without schedule | PASS | `test_scenario_a_*` |
| B Scheduled distribution | PASS | `test_scenario_b_*` |
| C Follow-up classification / Action Due | PASS | `test_scenario_c_*` |
| D Promise lifecycle | PASS | `test_scenario_d_*` |
| E Closure + reopened | PASS | `test_scenario_e_*` |
| F Schedule review / zero-outstanding | PASS | `test_scenario_f_*` |
| G Permission isolation | PASS | `test_scenario_g_*` |
| H Existing dashboard regression | PASS | `test_scenario_h_*` |
| I Business date boundary | PASS | `test_scenario_i_*` |
| J Responsive navigation | PASS | Playwright workflow + navigation |

## 11. Full regression

```
python manage.py check --settings=config.settings.test  → OK
python manage.py makemigrations --check --dry-run --settings=config.settings.test → No changes
python -m pytest -q
```

| Metric | Value |
| --- | --- |
| Previous B3A baseline | **677 passed** |
| Collected / passed | **689** |
| Failed / skipped | **0** |
| New tests | **12** (`test_dashboard_fee_dues_b4.py`; existing dashboard tests updated, not weakened) |
| Latest finance migration | `0013` (no `0014`) |

## 12. ORM measurements

See [`orm-measurements.json`](orm-measurements.json).

| Dataset | Queries | Duration |
| --- | --- | --- |
| Empty | 22 | ~227 ms |
| ~10 | 73 | ~87 ms |
| ~100 | 523 | ~517 ms |
| ~500 | 2523 | ~2158 ms |

Growth is dominated by **pre-existing** `aggregate_portfolio_due_summary` / per-admission schedule attachment (≈5 queries/admission). Follow-up date classifications use one OPEN aggregate. Further portfolio architectural optimization requires separate approval; no approximate finances; no new indexes/migrations.

## 13. Browser evidence

| Metric | Value |
| --- | --- |
| Screen states | **8** |
| Widths | 320, 375, 390, 768, 1024, 1440, 1920 |
| Combinations | **56** |
| Overflow failures | **0** |
| Console errors | **0** |
| Navigation workflow | Action Due / Missed / Outstanding deep links OK; Back OK |

Screenshots under `screenshots/`. Runner: `_browser_runner.py`. Results: `browser-results.json`.

## 14. Schema / production safety

- No models/fields/migrations added.
- Receipt base: ISSUANCE False, EXTERNAL False, VOID_READY True, SYNTHETIC False.
- Operational schedule activation **BLOCKED**.
- Live MOT **BLOCKED**.
- Neon / `.env` / production DB not accessed.
- No deployment.

## 15. Known limitations

- PostgreSQL concurrency verification pending
- B19 / P021 raw SQL / `QuerySet.update` bypass risks
- External MOT register / physical receipt reconciliation
- Operational activation approval
- Financial UAT / production deployment approval
- Large-N portfolio query growth (deferred architecture)
- Batch Action Centre grouping still unavailable
- Export deferred
- Settlement timing may be unavailable

## 16. Cleanup

Preview SQLite DBs removed after browser run. Temp ORM/test DBs destroyed with runner teardown. No credentials or real student data in evidence.

## 17. Git

**Uncommitted by design.** Do not commit until explicit P017-B4A authorization.

## 18. Recommendation

Ready for **P017-B4A** final acceptance and conditional Git checkpoint. Do not mark entire P017 complete until B4A. Do not claim production readiness.
