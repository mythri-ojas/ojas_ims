# Unified Finance Reporting Foundation Specification (P020-B1 / C84–C85)

**Status:** Development accepted with P020-B1/B1A.  
**Module:** `apps/finance/unified_financial_reporting.py`  
**Parent:** P020-A / C83 · freeze `finance.0022`  
**Migrations:** None

---

## 1. Scope implemented

| Capability | Status |
| --- | --- |
| Authorization context | Implemented |
| Reporting date context (IST / FY / presets) | Implemented (reuses `expense_report_periods`) |
| Metric registry (UF-*) | Implemented |
| Availability envelope | AVAILABLE / RESTRICTED / UNAVAILABLE / INTEGRITY_ERROR / DEFERRED |
| Zero vs unavailable | Implemented (Decimal `0.00` vs `amount=None`) |
| Representative UF-STU-VALID | Implemented (POSTED `Payment`, org-level, FI17) |
| Representative UF-EXP-VALID | Implemented via `payment_activity_for_period` / scoped payments |
| Representative UF-FC-VALID | Implemented via `payout_activity_for_period` |
| Scope compatibility guards | Implemented |
| UF-OUT-VALID / UF-DIFF-CO | Registered; amount **deferred** to later phase (compatibility evaluated) |
| UF-DIFF-RP | **Deferred** (C83) |
| UI / views / URLs / permissions | **Not** in B1 |

---

## 2. Public contracts

- `resolve_auth_context(user, selected_centre_ids=…)` → `UnifiedFinanceAuthContext`
- `resolve_date_context(preset=…, start=…, end=…, as_of=…)` → `UnifiedFinanceDateContext`
- `evaluate_metric(user, metric_id, …)` → `MetricEnvelope`
- `evaluate_foundation_metrics(user, …)` → `dict[str, MetricEnvelope]`
- `evaluate_scope_compatibility(auth, domains=…)` → `ScopeCompatibilityResult`
- `get_metric_definition` / `list_foundation_metric_ids` / `METRIC_REGISTRY`

Authorization is resolved **before** domain aggregation. Restricted results never carry amounts or drill-down metadata.

---

## 3. Reason codes

`OK`, `AUTH_REQUIRED`, `DOMAIN_PERMISSION_DENIED`, `CENTRE_SCOPE_DENIED`, `NO_AUTHORIZED_CENTRE`, `INCOMPATIBLE_SCOPE`, `MISSING_HISTORICAL_ATTRIBUTION`, `INVALID_DATE_RANGE`, `METRIC_DEFERRED`, `METRIC_NOT_IMPLEMENTED`, `FINANCIAL_INTEGRITY_ERROR`.

Public messages must not disclose unauthorized amounts, raw SQL, or secrets.

---

## 4. Legacy student Centre (FI17)

`Payment` has no Centre FK. UF-STU-VALID uses `CentreScopeMode.LEGACY_STUDENT_UNSCOPED`. Combined Centre-scoped metrics with student components are unavailable for membership-scoped users. Org-wide institute-level future composition may be compatibility-eligible without inventing Centre ownership.

---

## 5. EX20

Expense and faculty adapters use separate models/helpers. Faculty payouts never appear in UF-EXP-VALID.

---

## 6. Adopted technical decisions (UF-B1-01…20 → C84)

See `docs/DECISION_LOG.md` C84.

---

## 7. Limitations

- Full activity catalogue / combined ₹ calculations → P020-B2+
- Receivables/payables → B3
- Dashboard → B5
- Historical as-of, exports, GL, profit, payroll, tax → deferred
- PostgreSQL EXPLAIN / concurrency → pending (no Neon)
