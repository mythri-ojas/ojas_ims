# Unified Finance Dashboard Specification (P020-B5 / C92)

**Status:** **IMPLEMENTED** — Operations Dashboard Unified Financial Overview + Financial Action Centre.
**Preserve:** Existing operational KPIs, tables, Fee Dues / Expense / Faculty Compensation overview strips.
**Module:** `apps/finance/unified_financial_dashboard.py` (presentation only — reuses B1–B4 services).
**Schema:** no migration (`finance.0022` freeze).

---

## 1. Information hierarchy

```
Operations Dashboard
├── Existing header + six operational KPI cards (unchanged definitions)
├── Unified Financial Overview (#unified-finance-overview)
│   ├── GET reporting controls: uf_period, uf_start, uf_end, uf_centre
│   ├── Period activity cards (UF-STU-VALID, UF-EXP-VALID, UF-FC-VALID, UF-OUT-VALID, UF-DIFF-CO)
│   ├── Current financial position (UF-STU-RECV, payables components, UF-PAY-TOTAL)
│   ├── Student receivables distribution (org-level only; FI17)
│   ├── Financial exceptions (pending / retro — not payables)
│   ├── Six-month valid activity trends (labelled independently of selected period)
│   ├── Centre comparison (explicit selection or scoped ALL_AUTHORIZED ≤5; not auto for ORG_WIDE)
│   └── Financial Action Centre (authorized domain workflow counts)
├── Existing Fee Dues Overview
├── Existing Expense Overview
├── Existing Faculty Compensation Overview
└── Existing operational tables (Latest Admissions, collections, …)
```

---

## 2. Metric → service mapping

| Dashboard card | Metric ID | Authoritative path |
| --- | --- | --- |
| Valid Student Collections | UF-STU-VALID | `evaluate_metric` → B2 activity |
| Valid Ordinary Expense Payments | UF-EXP-VALID | `evaluate_metric` → B2/B4 |
| Valid Faculty Payouts | UF-FC-VALID | `evaluate_metric` → B2/B4 |
| Total Valid Recorded Outflows | UF-OUT-VALID | B1 compatibility + B2 |
| Recorded Collection–Outflow Difference | UF-DIFF-CO | B1 compatibility; **not profit** |
| Current Student Fee Receivables | UF-STU-RECV | B3 balances |
| Current Vendor / Reimb / Faculty Payables | UF-EXP-VENDOR / UF-EXP-REIMB / UF-FC-PAY | B3/B4 |
| Total Current Payables | UF-PAY-TOTAL | Compatible components only |
| Exceptions | UF-EXP-PEND / UF-FC-PEND / UF-EXP-RETRO | Workflow envelopes |
| Trends | TruncMonth series | `monthly_activity_series` (B2) |
| Centre comparison | per-Centre envelopes | `centre_comparison_report` (B4) |
| Action Centre | domain cards | Fee dues / expense / FC dashboard helpers |

Presentation never recalculates money. Unavailable → em dash; available zero → ₹0; restricted → omitted.

---

## 3. Date bases

| Section | Date basis |
| --- | --- |
| Period activity | Selected preset (default This Month) / custom inclusive IST |
| Current balances | Current as-of business date (Asia/Kolkata); independent of activity period |
| Trends | Last six calendar months through as-of (explicit label) |
| Centre comparison activity | Selected activity period |
| Centre comparison payables | Current as-of |

---

## 4. Centre scope labels

- Organization-level student finance (no Centre attribution — FI17).
- Selected Centre / All authorized Centres / Organization-wide (Director/Admin).
- Changing Centre selection must not relabel org-wide student metrics as Centre-specific.
- Unauthorized Centre GET → fail closed (no global fallback).
- Membership re-evaluated each request.

---

## 5. Financial Action Centre

Reuses authoritative counts from Fee Dues, Expense, and Faculty Compensation dashboard assemblers. Groups:

- Student Fee Actions
- Expense Actions (incl. recurring planning counts where exposed)
- Faculty Compensation Actions

No new approval/settlement workflows. No heterogeneous total. Hide unauthorized tiles.

---

## 6. Drill-down destinations

Existing routes only: Fee Dues, Expense Reports, Faculty Compensation Reports / Outstanding, approval workspaces. Unsupported destinations remain non-clickable. B6 consolidated report pages are out of scope.

---

## 7. Authorization & EX20

Independent domain permissions. Centre scope before aggregation. Faculty compensation never merged into ordinary expense. GET is read-only (no financial mutations).

---

## 8. Responsive / a11y / branding

Bootstrap 5.3 grids; seven widths 320–1920; official logo + design tokens; Inter / Plus Jakarta Sans; tabular INR; WCAG 2.2 AA targets (not claimed certified). Keyboard labels on reporting controls; progress bars have text equivalents.

---

## 9. Query budget

`UNIFIED_DASHBOARD_QUERY_BUDGET` documents presentation delta. ORG_WIDE Centre comparison requires explicit selection to avoid N×metric cost. Monthly trends use TruncMonth aggregation (bounded).

---

## 10. B6 drill-downs

Exact destinations live in Finance Reports (`unified_finance_reports`). See `UNIFIED_FINANCE_DRILLDOWN_MAPPING.md`.

## 11. Deferred

- P020-BA final acceptance
- UF-DIFF-RP
- Historical as-of reporting
- Student Centre backfill
- Permission expansion / production activation / exports / GL / bank / profit / payroll / tax
