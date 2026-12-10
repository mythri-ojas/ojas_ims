# 03 — Financial Reconciliation

Harness: `test_p020_ba_acceptance.py` using the accepted B3/B6 seed (340k+10k student split; Centre A/B expense + faculty).

## Scenario A — Organization activity (pre-reversal)

| Metric | Expected | Result |
| --- | --- | --- |
| UF-STU-VALID | ₹3,50,000 | PASS |
| UF-EXP-VALID | ₹1,30,000 | PASS |
| UF-FC-VALID | ₹1,47,500 | PASS |
| UF-OUT-VALID | ₹2,77,500 | PASS |
| UF-DIFF-CO | ₹72,500 if compatible else unavailable | PASS (compatibility respected) |

Dashboard cards and Finance Reports overview/outflows reconcile to the same envelopes.

## Scenario B — Current receivables

| Metric | Expected | Result |
| --- | --- | --- |
| UF-STU-RECV | ₹1,50,000 | PASS |

Admission agreed fee ₹5,00,000 − net paid ₹3,50,000. Distribution partition verified in B3; BA confirms aggregate.

## Scenario C — Current payables

| Metric | Expected | Result |
| --- | --- | --- |
| UF-EXP-VENDOR | ₹40,000 | PASS |
| UF-EXP-REIMB | ₹8,000 | PASS |
| UF-FC-PAY | ₹52,500 | PASS |
| UF-PAY-TOTAL | ₹1,00,500 | PASS |

Pending approvals / retro / recurring remain separate metric IDs and do not inflate UF-PAY-TOTAL.

## Scenario D — Centre comparison

| Scope | Outflows | Payables |
| --- | --- | --- |
| Centre A | ₹1,77,500 | ₹62,500 |
| Centre B | ₹1,00,000 | ₹38,000 |
| Compatible combined | ₹2,77,500 | ₹1,00,500 |

ORG_WIDE Centre comparison remains gated. FI17: Centre-scoped student metrics unavailable.

## Scenario E — Integrated reversals

Fixture: reverse student ₹10,000 (ba-10), expense ₹5,000, faculty ₹7,500.

| Metric | Expected | Result |
| --- | --- | --- |
| UF-STU-VALID | ₹3,40,000 | PASS |
| UF-EXP-VALID | ₹1,25,000 | PASS |
| UF-FC-VALID | ₹1,40,000 | PASS |
| UF-OUT-VALID | ₹2,65,000 | PASS |
| UF-STU-REV / EXP-REV / FC-REV | 10k / 5k / 7.5k | PASS |
| UF-STU-RECV | ₹1,60,000 | PASS |
| UF-PAY-TOTAL | ₹1,13,000 | PASS |
| Centre A payables | ₹75,000 | PASS |
| Centre B payables | ₹38,000 | PASS |

Original identities preserved (REVERSED status; amounts unchanged).

## Scenario F — Cross-period / current independence

Historical CUSTOM period (Nov 2025) does not change current UF-PAY-TOTAL / UF-STU-RECV as-of. Historical as-of deferred.

## Scenario G — Equal-value / join multiplication

Accepted B1–B6 guards preserved; BA asserts domain services + report population totals (no SUM DISTINCT monetary shortcut).

## Scenario H — Retrospective recognition

UF-EXP-RETRO remains a distinct metric; not included in UF-PAY-TOTAL. P018 definitions preserved.

## Scenario I — Employee reimbursement

UF-EXP-REIMB separate; ₹8,000 unchanged through vendor/faculty reversals.

## Scenario J — EX20 faculty separation

UF-EXP-* and UF-FC-* use distinct FinancialDomain values; no ExpensePayment duplication of faculty payouts.
