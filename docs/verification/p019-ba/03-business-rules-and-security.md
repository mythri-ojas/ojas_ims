# P019-BA — Business Rules and Security

## Preserved controls (PASS)

| Rule | Evidence |
| --- | --- |
| EX20 — no Expense/ExpensePayment for FC | FIN matrix; baseline expense counts unchanged |
| FC10 self-approval block | APR / E2E D |
| Overpay blocked | PAY / E2E J |
| Director-only reverse | PAY / E2E K |
| Pending ≠ obligation | FIN / E2E M |
| POSTED-only valid payouts | PAY / RPT |
| Reversal ≠ cash refund | DSH / RPT labels |
| Centre scope before aggregation | SEC / E2E U |
| Counsellor denied FC financials | SEC / browser dashboard_counsellor |
| Historical as-of deferred | ARC / RPT |
| D-P019-08 proofs deferred | ARC |
| No P020 combined P&L | DSH / docs |

## Permission matrix (re-verified)

| Capability | Dir | Admin | Manager | FINANCE | Counsellor |
| --- | --- | --- | --- | --- | --- |
| View reports / dashboard FC | Y | Y | Y | Y | N |
| Draft entitlements | Y | Y | Y | Y | N |
| Approve entitlements | Y | Y | N | N | N |
| Record payouts | Y | Y | N | Y | N |
| Reverse payouts | Y | N | N | N | N |

## Feature flags (PASS)

| Flag | Expected | Observed (base/local) |
| --- | --- | --- |
| RECEIPT_ISSUANCE_ENABLED | False | False |
| RECEIPT_EXTERNAL_REGISTER_VERIFIED | False | False |
| RECEIPT_VOID_INTEGRATION_READY | True (base default) | True in base; False forced in test settings |
| RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED | False (prod) | False base; True test-only |
