# Expense Dashboard Specification (P018-B7)

**Status:** Implemented and accepted under **C65–C66**.
**Parent:** `docs/EXPENSE_REPORTING_SPECIFICATION.md` (B6 / C63–C64)
**Assembler:** `apps/finance/expense_dashboard.py`
**Integration:** `apps/core/dashboard.py` → `apps/core/templates/core/dashboard.html`
**Evidence:** `docs/verification/p018-b7a/`

---

## 1. Scope

Integrate Expense Management into the existing Operations Dashboard:

- Expense Overview (six primary metrics)
- Expense Action Centre
- Monthly trend (last six calendar months)
- Category analysis (current month)
- Today’s recorded expense payments
- Recent expense records (latest five)

**Out of scope:** P018-BA consolidation phase, P019 faculty compensation, P020 combined income/expense, P&L, exports, new sidebar menus.

---

## 2. Decisions (DE01–DE25 / C65)

Preserve existing dashboard and Fee Dues; dedicated Expense Overview; reuse B6 reporting services; current-month activity for obligations/payments; current payable balances with as-of date; authorized Centre scope; separate vendor/reimbursement/retrospective/pending; six-month trend; today payments by actual payment date; Cash/UPI/Bank/Card; reversals separate; recurring operational actions; exact report drill-downs; latest five expenses; normal navigation refresh; unauthorized metrics hidden (not ₹0); recurring estimates excluded; faculty deferred; P020 deferred; no migration.

---

## 3. Metric sources

| Dashboard card | B6 helper | Date basis |
| --- | --- | --- |
| Approved Obligations | `current_approved_obligations` + month `expense_date` filters | Expense date (current month) |
| Valid Recorded Payments | `payment_activity_for_period(THIS_MONTH)` | Actual payment date |
| Vendor Payables | `current_approved_obligations` (no month cohort) | Current as-of |
| Reimbursement Payables | same | Current as-of |
| Pending Approval | `operational_counts` | Current lifecycle |
| Recognition Pending | annotated approved `ORG_ALREADY_PAID` with `paid_amount=0` | Current EX07 |

Drill-downs use existing `expense_list`, `expense_pending_list`, `expense_reports`, and `recurring_expense_list` query parameters.

---

## 4. Permissions

Gate: `can_view_expenses` (Director, Admin, Manager, Finance). Counsellor and other roles: section omitted entirely. Centre scope via existing expense helpers. Unscoped legacy admissions/enquiries/Fee Dues populations unchanged.

---

## 5. Historical balances

Payable cards are **current** balances. Historical as-of reconstruction remains deferred (ER17 / B6).
