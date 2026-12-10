# P022-B3 Faculty Compensation UAT Report

**Status:** TECHNICAL PASS — PENDING HUMAN REVIEW

Faculty compensation remains independent of ordinary Expense and ExpensePayment records (EX20). No payroll records were created.

Fixed compensation of ₹10,000.00 remained ₹10,000.00 when unrelated collections changed. Percentage compensation used posted payment-time batch collections: 40% of ₹50,000.00 calculated ₹20,000.00. Reversed payments and null batch attribution were excluded.

Agreements preserved Centre snapshots and active terms. Entitlements were not payable before approval. Self-approval was rejected. Finance cannot manage agreements or approve entitlements. Counsellor cannot approve.

Payout reconciliation: approved ₹20,000.00, valid paid ₹20,000.00, outstanding ₹0.00. Overpayment was rejected. Reversal of ₹7,000.00 left valid paid ₹8,000.00 and outstanding ₹12,000.00. Payout identifiers follow FCPAY-YYYY-####. Reversal is Director-only.

Batch contribution without a compatible batch scope returned unavailable and is not net profit. Student Centre ownership was not inferred.
