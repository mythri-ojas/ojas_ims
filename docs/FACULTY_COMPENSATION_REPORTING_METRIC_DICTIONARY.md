# Faculty Compensation Reporting Metric Dictionary (P019-B5)

**Status:** Accepted with C77–C78; dashboard reuse C79–C80.
**Service:** `apps/finance/faculty_compensation_reports.py` (B5) · `apps/finance/faculty_compensation_dashboard.py` (B6 strip)
**EX20:** Faculty metrics never include Expense / ExpensePayment / student Payment except the explicitly gated batch contribution student-collections input.

| Metric | Purpose | Source | Included | Excluded | Formula | Date basis | Centre scope | Reversal | Drill-down |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Approved obligations (current) | Current approved payable stock | `FacultyCompensationEntitlement` | APPROVED | Draft/pending/rejected/cancelled; config rates | Σ `calculated_amount` | Current as-of IST business date | Before aggregation | N/A | Entitlement register `status=APPROVED` |
| Valid paid (current) | Settled portion of current obligations | `FacultyCompensationPayout` POSTED | POSTED | REVERSED | Σ POSTED `amount` for scoped approved entitlements | Current | Same | Excluded from valid | Entitlement register |
| Current outstanding | Remaining payable | Entitlement − valid paid | APPROVED with outstanding &gt; 0 | Fully paid | Approved − valid POSTED | **Current as of IST today** (not historical as-of) | Same | Increases outstanding | Outstanding register |
| Pending approval amount | Pipeline, not obligation | Entitlements PENDING_APPROVAL | Pending | Approved | Σ calculated_amount | Current | Same | N/A | Register pending filter |
| Valid POSTED in period | Activity | Payouts POSTED | POSTED with `payment_date` in period | REVERSED | Σ amount | Actual **payment_date** | Same | Excluded | Payout register / overview |
| Gross original recorded | Original recording activity | Payouts any status | Rows with `payment_date` in period | — | Σ amount | Actual **payment_date** | Same | Later reverse still counted in gross month | Monthly / overview |
| Reversal adjustments | Adjustment activity | REVERSED payouts | REVERSED | POSTED | Σ amount | **`reversed_at` IST date** | Same | Shown as adjustment, **not cash refund** | Reversal report |
| Net adjusted movement | Gross − reverse adj. for period | Derived | — | — | Gross − reversal adjustments | Mixed bases (labelled) | Same | May be negative | Overview |
| Faculty / batch / course / centre / scheme groups | Dimensional current balances | Approved entitlements + POSTED payouts | Approved | Non-approved | Group Σ approved; paid via POSTED payout grouping | Current | Same | Paid excludes reversed | Filtered registers |
| Payment mode valid/gross/reversal | Mode mix | Payouts | Per mode | — | Counts/sums as above | payment_date / reversed_at | Same | Separate column | Mode report |
| Batch contribution — collections | Student attributed collections | `Payment` POSTED `batch_at_payment` | POSTED attributed | NULL attribution, REVERSED | Σ amount in period | payment_date | Requires payment view + FC scope | N/A | Contribution report |
| Obligation-based contribution | Collections − approved FC | Derived | — | Ordinary Expense | Collections − approved obligations | Mixed (labelled) | Gated | N/A | Contribution |
| Collections less payouts | Recorded cash difference | Derived | — | Ordinary Expense | Collections − valid FC payouts | Period | Gated | N/A | Contribution |
| Historical as-of outstanding | — | — | — | — | **Deferred** (`HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED=False`) | — | — | — | — |
| Dashboard approved (month) | Month approval activity | Entitlements APPROVED | `approved_at` in month | Non-approved | Σ calculated_amount | Approval date (IST) | Before aggregation | N/A | Reports overview THIS_MONTH |
| Dashboard valid payouts (month) | Month cash activity | Payouts POSTED | payment_date in month | REVERSED | Σ amount | Actual payout date | Same | Excluded | Payment mode THIS_MONTH |
| Dashboard current outstanding | As-of payable | Same as Current outstanding | APPROVED | Pending | Approved − valid POSTED | Current as of IST | Same | Increases outstanding | Outstanding register |
| Dashboard settlement distribution | Approved vs settled bar | Current approved population | APPROVED | Pending | Settled + outstanding = approved | Current | Same | Settled excludes reversed | Overview / outstanding |
| Dashboard unpaid / partial counts | Settlement counts | Annotated entitlements | APPROVED | Non-approved | Derived UNPAID / PARTIALLY_PAID | Current | Same | N/A | Entitlement settlement filters |

Neither contribution metric is **net profit**. Ordinary Expense is excluded until P020. Dashboard strip does not invent a second money engine.
