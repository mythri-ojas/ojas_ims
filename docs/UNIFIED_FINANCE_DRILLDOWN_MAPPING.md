# Unified Finance Drill-Down Mapping (P020-B6 / C94)

Dashboard metric → Finance Reports destination. Amounts and counts must reconcile to the authorized filtered population.

| Metric | Report | Domain | Date basis | Lifecycle |
| --- | --- | --- | --- | --- |
| UF-STU-VALID | `student_collections` | student | payment_date | POSTED |
| UF-EXP-VALID | `expense_payments` | expense | payment_date | POSTED |
| UF-FC-VALID | `faculty_payouts` | faculty | payment_date | POSTED |
| UF-OUT-VALID | `outflows` | combined | payment_date | POSTED |
| UF-DIFF-CO | `overview` | combined | period | POSTED |
| UF-STU-RECV | `receivables` | student | current as-of | current |
| UF-STU-OD / DUE-TODAY / UPCOMING / UNSCHED / REVIEW | `receivables` (+ Fee Dues installments tabs) | student | current as-of | current |
| UF-EXP-VENDOR | `payables` (+ expense payables register) | expense | current as-of | current |
| UF-EXP-REIMB | `payables` (+ reimbursement report) | expense | current as-of | current |
| UF-FC-PAY | `payables` (+ FC outstanding list) | faculty | current as-of | current |
| UF-PAY-TOTAL | `payables` | combined | current as-of | current |
| UF-EXP-PEND / UF-FC-PEND / UF-EXP-RETRO | `exceptions` | workflow | workflow | pending/retro |

Centre-sliced student metrics remain unavailable (FI17) — non-clickable / unavailable envelopes.

Source detail authorization is re-checked at destination registers (expense detail, FC detail, fee dues, admissions). Report access does not grant source detail access.
