# Expense Reporting Specification (P018-B6)

**Status:** Implemented and accepted under **C63–C64**.
**Parent:** `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md` (EX17 / EX21)
**Metric dictionary:** `docs/EXPENSE_REPORTING_METRIC_DICTIONARY.md`
**Services:** `apps/finance/expense_reports.py`, `expense_report_periods.py`
**Evidence:** `docs/verification/p018-b6a/`

---

## 1. Scope

Advanced Expense Register filters/columns and an Expenses → **Reports** workspace with:

Financial overview, category/centre/monthly/vendor analysis, outstanding payables, payment mode, approval status, reversal register, reimbursement, retrospective (EX07), recurring (estimates excluded).

**Out of scope (B6):** CSV/Excel/PDF, P&L, GL, faculty compensation, GST filing. Dashboard KPIs delivered separately in **P018-B7** (`docs/EXPENSE_DASHBOARD_SPECIFICATION.md`).

---

## 2. Decisions (ER01–ER30 / C63)

Reporting inside Expenses; default period This Month; presets Today/This Week/This Month/Last Month/FY Apr–Mar/Custom; Asia/Kolkata; centre auth with All Centres = authorized only; separate obligation vs payment date bases; reversals separate; current payables labelled; no fabricated historical as-of balances; EX07/reimbursement/recurring estimate rules preserved; CSS distribution bars (no new chart CDN); drill-downs; page size 20; exports deferred; existing roles; B7 deferred.

---

## 3. Architecture

Read-only aggregates on scoped `Expense` / `ExpensePayment` querysets. Paid amounts via correlated subqueries (no join multiplication). Period resolver in `expense_report_periods.py`. No new transaction models; no persisted report totals; no migration required for B6.

---

## 4. Historical balance limitation

B6 does **not** reconstruct historical as-of payable balances. Payable KPIs are **current** balances as of the business date, optionally for an expense-date cohort. Documented on the overview UI.

---

## 5. Navigation

Single Expenses sidebar entry. Internal links: Register · Recurring · Reports · Categories.
