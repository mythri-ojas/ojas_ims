# Faculty Compensation Dashboard Specification (P019-B6)

**Status:** Development accepted with C79–C80 (P019-B6 / B6A).  
**Surface:** Operations Dashboard `/` — Faculty Compensation Overview strip.  
**Assembler:** `apps/finance/faculty_compensation_dashboard.py`  
**Wiring:** `apps/core/dashboard.py` → `apps/core/templates/core/dashboard.html`  
**Schema:** No new migration (remains `finance.0022`).

## Decisions (FD01–FD25 → C79)

| ID | Decision |
| --- | --- |
| FD01 | Dedicated Faculty Compensation Overview on existing dashboard |
| FD02 | Preserve all existing dashboard functionality |
| FD03 | Reuse authoritative B5 reporting services |
| FD04 | Default activity period = current calendar month |
| FD05 | Asia/Kolkata business dates |
| FD06 | Role authorization before metrics |
| FD07 | Centre authorization before aggregation |
| FD08 | Approved compensation ≠ recorded payouts |
| FD09 | Valid payouts = POSTED only |
| FD10 | Current outstanding independent of activity period |
| FD11 | Pending approvals separate from obligations |
| FD12 | Unpaid / partial counts from current approved entitlements |
| FD13 | Reversal adjustments use actual reversal date |
| FD14 | Reversals are not cash refunds |
| FD15 | Monthly trend = latest six calendar months |
| FD16 | Settlement distribution from one current approved population |
| FD17 | Cards link to exact authorized destinations |
| FD18 | Unauthorized metrics hidden / unavailable (never false ₹0) |
| FD19 | Dashboard requests read-only |
| FD20 | No new financial transactions |
| FD21 | Ordinary Expense totals remain separate |
| FD22 | Student collection metrics unchanged |
| FD23 | No new migration |
| FD24 | No combined institute profit/loss |
| FD25 | P020 deferred |

Historical as-of outstanding remains deferred (`HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED=False`).

## Placement

After Expense Overview, before Latest Admissions / Course-wise Enquiries row. No new sidebar destination.

## Primary cards

1. **Approved Compensation (month)** — approval-date activity this month  
2. **Valid Faculty Payouts (month)** — POSTED by actual payout date  
3. **Current Outstanding** — current approved − valid POSTED (as-of IST)  
4. **Pending Approval** — amount + count (not obligations)  
5. **Unpaid Entitlements** — count  
6. **Partially Paid Entitlements** — count  

## Supporting sections

- Current Settlement Distribution (approved = settled + outstanding)  
- Faculty Compensation Action Centre (pending / unpaid / partial / reversals this month)  
- Monthly Compensation Trend (6 months)  
- Current-month payout layers (gross / valid / reversal / net)  
- Top 5 by Current Outstanding  

## Permissions

Same as B5 reports: Director, Admin, Manager, FINANCE. Counsellor: section omitted.  
Centre: `scope_queryset_by_centre` / org-wide roles (Director + Admin).

## EX20

Dashboard GET never creates/modifies Expense, ExpensePayment, Payment, FacultyCompensationPayout, entitlements, or sequences. Faculty totals are never merged into Expense Overview.

## Performance

Helper query budget delta: 45. Measured helper queries **29** flat across 0…1000 synthetic entitlements. Full dashboard **114** flat (budget 129).
