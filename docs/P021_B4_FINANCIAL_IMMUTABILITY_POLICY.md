# P021-B4 — Financial Immutability Policy

## Immutable after create (application save)

- Identity: payment/receipt/expense-payment/payout numbers  
- Amounts, dates, modes, snapshots  
- Terminal REVERSED / VOID rows and reversal/void metadata  

## Allowed transitions

- POSTED → REVERSED via authoritative reverse services  
- ISSUED → VOID via authorized void path (`_allow_official_void_transition`)  
- Draft expense/entitlement editing before approval  

## Residual

`QuerySet.update`, raw SQL, and privileged DB access can still bypass Python `save()` guards. Documented limitation of F-FIN-01. No DB triggers in B4.
