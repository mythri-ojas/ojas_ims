# Unified Finance Reporting Specification (P020-B6 / C94)

**Status:** **IMPLEMENTED** — Finance Reports workspace + exact dashboard drill-downs.
**Module:** `apps/finance/unified_financial_reports.py`
**View:** `apps/finance/unified_financial_report_views.py`
**URL:** `/finance/reports/` (`unified_finance_reports`)
**Schema:** `finance.0022` (no migration). No exports.

## Report catalogue

| Report key | Title | Date basis |
| --- | --- | --- |
| `overview` | Consolidated Overview | Period activity + current as-of |
| `student_collections` | Student Collections | `payment_date` POSTED |
| `expense_payments` | Ordinary Expense Payments | `payment_date` POSTED |
| `faculty_payouts` | Faculty Payouts | `payment_date` POSTED |
| `outflows` | Recorded Outflows | Compatible combined; domain tabs |
| `reversals` | Reversal Adjustments | `reversed_at` IST |
| `receivables` | Current Receivables | Current as-of |
| `payables` | Current Payables | Current as-of |
| `centres` | Centre Comparison | Period + current; ORG_WIDE gated |
| `monthly` | Monthly Activity | TruncMonth six months |
| `payment_mode` | Payment Mode Analysis | Period POSTED by domain |
| `exceptions` | Financial Exceptions | Workflow (not payables) |

## Cross-domain activity approach

Separate authorized domain tabs with reconciled combined totals. No invented general-ledger register, debit/credit classifications, or merged unsorted cross-domain page that would break authorization or pagination.

## Filters (GET)

`report`, `period` (default This Month), `uf_start`/`uf_end`, `centre`, `q`, `domain`, `page`.

Totals are computed on the full authorized filtered population **before** pagination (20 rows/page).

## Authorization

`can_view_unified_finance_reports` = OR of existing payment/fee dues/expense/faculty report permissions. No new role grants. Domain sections still fail closed independently. Unauthorized Centre selection fails closed.

## Drill-downs

See `docs/UNIFIED_FINANCE_DRILLDOWN_MAPPING.md`. Dashboard B5 cards link to exact B6 report populations where supported.
