# P022-B4 Financial Reconciliation Report

**Status:** ZERO UNEXPLAINED FINANCIAL RECONCILIATION VARIANCE  
**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED  
**Source:** authoritative services and persisted synthetic records  
**Evidence:** `docs/verification/p022-b4/financial-reconciliation.json`

## Mandatory example before reversal

| Metric | Expected | Actual | Variance |
| --- | --- | --- | --- |
| Valid student collections | 200000.00 | 200000.00 | 0.00 |
| Valid ordinary expense payments | 70000.00 | 70000.00 | 0.00 |
| Valid faculty payouts | 40000.00 | 40000.00 | 0.00 |
| Consolidated recorded outflows | 110000.00 | 110000.00 | 0.00 |
| Collection-outflow difference | 90000.00 | 90000.00 | 0.00 |
| Current student receivables | 75000.00 | 75000.00 | 0.00 |
| Current vendor payables | 30000.00 | 30000.00 | 0.00 |
| Current employee reimbursement payables | 5000.00 | 5000.00 | 0.00 |
| Current faculty payables | 20000.00 | 20000.00 | 0.00 |
| Consolidated current payables | 55000.00 | 55000.00 | 0.00 |

Cash collections were ₹1,60,000.00. Online UPI collections were ₹40,000.00. Receipt records were not added to collections.

## Mandatory example after reversal

| Metric | Expected | Actual | Variance |
| --- | --- | --- | --- |
| Valid student collections | 190000.00 | 190000.00 | 0.00 |
| Valid ordinary expense payments | 65000.00 | 65000.00 | 0.00 |
| Valid faculty payouts | 35000.00 | 35000.00 | 0.00 |
| Valid recorded outflows | 100000.00 | 100000.00 | 0.00 |
| Collection-outflow difference | 90000.00 | 90000.00 | 0.00 |
| Current student receivables | 85000.00 | 85000.00 | 0.00 |
| Consolidated current payables | 65000.00 | 65000.00 | 0.00 |

Original transaction history remained. Reversal adjustments were reported separately by reversal date. Reversals are labelled as reversal adjustments, not refunds. The reversal page states that reversal adjustments are not refunds or cash recovery.

## Outstanding distribution

| Category | Amount |
| --- | --- |
| Confirmed overdue | 20000.00 |
| Due today | 10000.00 |
| Upcoming scheduled | 25000.00 |
| Unscheduled outstanding | 15000.00 |
| Review required | 5000.00 |
| Total outstanding | 75000.00 |

The category sum equals total outstanding. No residual balancing plug was used.

## Separation checks

- Pending expense approval ₹8,000.00 remained outside vendor payables.
- Retrospective recognition pending ₹7,000.00 remained outside vendor payables.
- Recurring estimate ₹34,300.00 was not counted as an actual payment.
- Faculty compensation remained separate from ordinary expense payments.
- Current balances remained independent of the Last Month activity filter.

## Terminology

UF-DIFF-CO is the recorded collection-outflow difference. It is not net profit, bank balance, available cash, or accounting cash flow. UF-DIFF-RP remains deferred.
