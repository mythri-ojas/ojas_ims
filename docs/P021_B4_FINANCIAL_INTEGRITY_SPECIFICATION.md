# P021-B4 — Financial Integrity, Approvals, Reversals and Concurrency Specification

**Decisions:** C105 (implement), C106 (accept)  
**Baseline:** P021-B3/B3A `84aca7f33c33203dda65f35a83ab307dc83e90fd`  
**Schema:** additive `finance.0023_expense_payment_immutability_b4`  
**Production:** NOT AUTHORIZED  

## Requirements

FI-S01–FI-S45 adopted where compatible. No permission expansion. No financial calculation changes.

## Remediation summary

| Finding | Correction | Status |
| --- | --- | --- |
| **F-FIN-01** | ExpensePayment `save()` freeze; reversal CheckConstraint; finance admin `has_change_permission=False`; document QuerySet.update/raw SQL residual | **Partially remediated and verified** (application paths); privileged SQL residual remains |
| **F-FIN-02** | `create_official_receipt` enforces `receipt_issuance_is_active()` before MOT allocation | **Remediated and verified** |
| **F-PG-01** | No isolated PostgreSQL in-repo; concurrency scenarios documented; SQLite sequential equivalents PASS | **OPEN** |

## Receipt safety defaults (preserved)

ISSUANCE False · EXTERNAL False · VOID True · SYNTHETIC False (test SYNTHETIC True intentional).
