# P022-B3 Business Review Guide

**Status:** PENDING HUMAN REVIEW — no fabricated sign-off.
**Passwords:** use local `.uat/credentials.local.txt` only; never commit usable passwords.

## Isolated startup

1. Use `DJANGO_SETTINGS_MODULE=config.settings.uat` and the disposable `.uat/` database only.
2. Run `python manage.py migrate --settings=config.settings.uat`.
3. Run `python manage.py seed_uat_synthetic --settings=config.settings.uat`.
4. Sign in with synthetic users from the local credentials file: Director, Admin, Manager, Finance, Counsellor.
5. Confirm operational receipt issuance remains disabled.

## Reviewer walkthrough

| Role | Review |
| --- | --- |
| Director | Approve expenses created by another user; reject self-approval; reverse a posted expense payment with a reason; reverse a faculty payout; review expense and faculty reports. |
| Admin | Approve or reject pending expenses and entitlements; confirm Admin cannot reverse expense payments or faculty payouts. |
| Manager | Create and submit an expense; create agreements and entitlement drafts; confirm Manager cannot approve or record payments. |
| Finance / Accountant | Record vendor settlement, employee reimbursement, and faculty payout; confirm Finance cannot approve own submissions or manage agreements. |
| Counsellor | Confirm expense and faculty compensation screens are denied. |

## Workflows

1. Create an expense category, then reject a case-insensitive duplicate.
2. Create a vendor obligation draft, attach private evidence or record a missing-document reason, submit, and approve as a different Director or Admin.
3. Record partial vendor settlement ₹8,000 then ₹7,000 against ₹20,000. Confirm payable ₹5,000. Reject ₹6,000. Record ₹5,000 and confirm payable ₹0.
4. Record employee reimbursement ₹2,500 against an approved employee-funded expense of ₹6,000. Confirm employee payable ₹3,500 and vendor payable ₹0.
5. Approve an already-paid organization expense of ₹12,000 and recognize the historical payment once, using the actual payment date and a backdate reason.
6. Reverse a ₹7,000 posted payment and confirm history is retained and the amount is not treated as a refund.
7. Create a monthly recurring template, generate one draft, reject a duplicate generation, skip with a reason, and pause/resume.
8. Create a fixed ₹10,000 agreement and a 40% agreement. Confirm percentage basis is posted payment-time batch collections.
9. Approve an entitlement as a different user, record partial and full payouts, reject overpayment, and reverse as Director.
10. Compare expense reports, faculty reports, and dashboard drill-downs with the reconciliation checklist.

## Financial reconciliation checklist

- Vendor settlement: approved 20000.00, valid paid 20000.00, payable 0.00.
- Employee reimbursement: paid 2500.00, employee payable 3500.00, vendor payable 0.00.
- Retrospective recognition: recorded 12000.00, pending 0.00.
- Expense reversal: valid paid 8000.00, payable 12000.00.
- Recurring estimate is not counted again as actual expenditure.
- Faculty payout: valid paid 20000.00, payable 0.00.
- Faculty reversal: valid paid 8000.00, outstanding 12000.00.
- Combined obligations 160000.00, outflows 110000.00, payables 50000.00 before reversal.
- After reversal: outflows 95000.00, payables 65000.00, reversal adjustments 15000.00.

## Known limitations

- Human business sign-off is pending.
- Historical as-of payable reconstruction is deferred.
- Production private storage, PostgreSQL concurrency, and deployment remain pending.
- Percentage compensation uses posted `Payment.batch_at_payment` collections. Unattributed and reversed payments are excluded.
- Batch contribution is unavailable without a compatible batch scope and is not net profit.
- Faculty compensation does not create ordinary expenses (EX20).
- No payroll, GST filing, Vendor Master, exports, or automatic scheduler.

## Defect reporting

Record defects using `docs/P022_UAT_DEFECT_MANAGEMENT_PROCESS.md`. Do not include passwords or personal data.

## Unsigned sign-off

Use `docs/P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md`. Leave signature, name, and date blank until a human reviewer completes them.

| Role | Name | Decision | Date | Signature |
| --- | --- | --- | --- | --- |
| Director | | | | |
| Admin | | | | |
| Manager | | | | |
| Finance / Accountant | | | | |
