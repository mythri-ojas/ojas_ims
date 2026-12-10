# P022-B2 Financial Reconciliation Report

**Phase:** P022-B2 / B2A  
**Baseline HEAD:** `7b84165821354be80635f0371d463c0be314be3a`  
**Evidence:** `docs/verification/p022-b2/financial-reconciliation.json`  
**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED

## Sampled reconciliations (all variance 0.00)

| Scenario | Expected outcome | Actual |
| --- | --- | --- |
| UAT-PAY-002 | paid 3000 / out 12000 | matched |
| UAT-PAY-008 | settled paid 15000 / out 0 | matched |
| UAT-PAY-011 | fee 12000 / paid 6000 / out 6000 | matched |
| UAT-PAY-021 | after reverse paid 5000 / out 10000 | matched |
| UAT-RCT-005 | VOID snapshot paid 9000 / out 6000; live paid 5000 / out 10000 | matched |
| UAT-DUES-003 | FIFO rem 0/2500/4000; paid 8500 / out 6500 | matched |
| UAT-DUES-004 | unscheduled rem 3000 after 9000 on partial schedule | matched |
| UAT-DUES-022 | overdue/due_today/upcoming sum to outstanding | matched |
| UAT-E2E-AN | lifecycle end paid 8500 / out 6500 VOID CLOSED review | matched |
| Outstanding distribution | overdue 7000 + due today 3000 + upcoming 10000 + unscheduled 5000 + review 2000 = 27000 | matched; variance 0.00 |
| Dashboard cards | total outstanding 27000 matches category sum | matched; variance 0.00 |
| Cross-period ₹4,000 | Period A gross 4000 / valid 0; reversal day adjustment 4000 / net -4000 | matched; variance 0.00 |
| Daily collections | cash 1000 + UPI 2000 + bank 3000 + card 400 = 6400 | matched |

## Hard statements

**ZERO UNEXPLAINED FINANCIAL RECONCILIATION VARIANCE on sampled mandatory scenarios.**  
**HUMAN REVIEW PENDING.**  
**PRODUCTION NOT AUTHORIZED.**
