# 05 — Dashboard, Reports, Drill-Downs

## Executive Dashboard

Preserved six operational KPIs:

1. Total Admissions  
2. Total Enquiries  
3. Ongoing Batches  
4. New Enquiries  
5. Enquiry Follow-ups  
6. Dues Follow-ups  

Unified Financial Overview + Financial Action Centre remain presentation-only over `evaluate_metric` / domain helpers.

## Finance Reports catalogue (B6)

overview, student_collections, expense_payments, faculty_payouts, outflows, receivables, payables, centres, monthly, payment_mode, reversals, exceptions.

Page size **20**; aggregates before pagination; GET-only filters.

## Exact drill-downs

Dashboard activity/balance cards deep-link to Finance Reports with matching report key and preserved filters (`docs/UNIFIED_FINANCE_DRILLDOWN_MAPPING.md`). Unsupported destinations remain non-clickable.

## Read-only

GET dashboard / reports do not mutate Payment / ExpensePayment / Faculty payout / membership / sequence rows.
