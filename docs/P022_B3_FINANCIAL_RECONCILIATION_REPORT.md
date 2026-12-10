# P022-B3 Financial Reconciliation Report

**Variance rule:** zero unexplained variance. Decimal arithmetic only.
**Scope:** compatible synthetic B3 populations. This is the B3 boundary, not B4 unified acceptance.
**Human review:** PENDING HUMAN REVIEW

| Scenario | Expected / recorded values | Variance |
| --- | --- | --- |
| vendor-settlement | approved=20000.00, valid_paid=20000.00, payable=0.00 | 0.00 |
| employee-reimbursement | valid_paid=2500.00, employee_payable=3500.00, vendor_payable=0.00 | 0.00 |
| retrospective-recognition | valid_recorded=12000.00, pending=0.00, payment_date=2026-12-07 | 0.00 |
| expense-reversal | valid_paid=8000.00, payable=12000.00, reversal_adjustment=7000.00 | 0.00 |
| recurring-separation | estimate=34300.00, approved_obligation=34300.00, valid_payment=34300.00, payable=0.00, approved_before=0.00 | 0.00 |
| faculty-payout | approved=20000.00, valid_paid=20000.00, payable=0.00 | 0.00 |
| faculty-reversal | valid_paid=8000.00, outstanding=12000.00, reversal_adjustment=7000.00 | 0.00 |
| integrated-before-reversal | combined_obligations=160000.00, combined_outflows=110000.00, combined_payables=50000.00 | 0.00 |
| integrated-after-reversal | valid_expense_payments=60000.00, valid_faculty_payouts=35000.00, combined_outflows=95000.00, expense_payable=40000.00, faculty_payable=25000.00, combined_payables=65000.00, reversal_adjustments=15000.00 | 0.00 |
| cross-period-expense | period_a_gross=10000.00, period_a_valid_after_reversal=0.00, period_b_reversal_adjustment=10000.00, period_b_net=-10000.00, current_outstanding=10000.00, november_gross=10000.00, december_reversal=10000.00 | 0.00 |
| cross-period-faculty | period_a_gross=10000.00, period_a_valid_after_reversal=0.00, period_b_reversal_adjustment=10000.00, period_b_net=-10000.00, current_outstanding=10000.00 | 0.00 |

All recorded rows have variance **0.00**. No balancing plugs were used.
Faculty compensation remains separate from ordinary Expense and ExpensePayment records (EX20).
