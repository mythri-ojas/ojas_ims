# Unified Finance Centre Reporting Specification — P020-B4

**Status:** Development accepted (C90–C91)  
**Module:** `apps/finance/unified_financial_centres.py`  
**Schema:** No migration (baseline remains `finance.0022`)

## Scope

Centre-wise activity and current payable reporting with scope compatibility. No UI. No student Centre backfill. UF-DIFF-RP and historical as-of remain deferred.

## Centre identity

Aggregation keys use stable `Centre.pk`. Display labels come from the current Centre master (`code`, `name`). Historical expense/faculty snapshots remain documentary; renaming a Centre does not split or merge financial groups.

## Supported scopes

| Mode | Behavior |
| --- | --- |
| SELECTED | Explicit authorized Centre set (deduplicated); unauthorized selection → `CENTRE_SCOPE_DENIED` |
| ALL_AUTHORIZED | Membership Centres for scoped users |
| ORG_WIDE | Director/Admin active Centres per Centre Foundation |
| NONE | No Centre-scoped expense/FC access |

## Student finance (FI17)

Centre-sliced student activity, receivables, and UF-DIFF-CO/NET are **unavailable** (`LEGACY_STUDENT_CENTRE_UNSCOPED`) when an explicit Centre selection is requested. Organization-level student metrics remain available without Centre selection under existing permissions.

## Centre comparison

`centre_comparison_report()` returns per-Centre rows for authorized Centres only, plus aggregates for the same population. Available monetary cells must reconcile: sum(rows) == aggregate.

## APIs

- `evaluate_for_centre(user, metric_id, centre_id, ...)`
- `centre_comparison_report(user, ...)`
- `centre_monthly_activity(user, domain=expense|faculty, centre_id=...)`
- `list_centre_reporting_metric_ids()`

## Safety

Read-only. No permission expansion. EX20 preserved. Pending/retro/recurring remain separate from approved payables.
