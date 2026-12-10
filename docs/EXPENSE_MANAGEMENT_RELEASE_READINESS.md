# Expense Management — Release Readiness (P018-BA / C67)

## Development acceptance

**ACCEPTED** under P018-BA. Feature development for Expense Management (categories, centres, create/approve/pay/reverse, recurring, reports, dashboard) is complete for Release 1 development scope.

## Classification of remaining issues

| Item | Class |
| --- | --- |
| Durable private object storage for attachments | **B** Production deployment blocker |
| Isolated PostgreSQL concurrency tests | **B** / **D** Pending environment |
| PostgreSQL EXPLAIN plans | **D** Documented limitation |
| Operational Centre initialization | **B** Operational gate |
| Operational membership initialization | **B** Operational gate |
| Neon production migration | **B** Production gate |
| Fee schedule activation | **B** Blocked by policy |
| Live MOT issuance | **B** Blocked (ISSUANCE/EXTERNAL False) |
| B19/P021 financial immutability | **D** Outstanding broader safeguard |
| Historical as-of payable reporting | **C** Deferred (ER17) |
| CSV / Excel / PDF exports | **C** Deferred (EX22) |
| Faculty compensation | **C** Deferred to P019 |
| Combined income/expense (P020) | **C** Deferred |
| Push / merge / deploy | **B** Not authorized |

**A** = development acceptance blocker (none open for P018-BA).  
**B** = production deployment blocker.  
**C** = deferred approved functionality.  
**D** = documented limitation.

## Production safety defaults

| Flag | Expected |
| --- | --- |
| RECEIPT_ISSUANCE_ENABLED | False |
| RECEIPT_EXTERNAL_REGISTER_VERIFIED | False |
| RECEIPT_VOID_INTEGRATION_READY | True (base default) |
| RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED | False (base); True only in test settings |

## Verdict

Development accepted. **Production deployment is not authorized** until Class B items are separately authorized and completed.
