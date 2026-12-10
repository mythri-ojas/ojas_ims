# P021-B4 — Financial Mutation Surface Inventory

Authoritative services remain the control plane: `record_payment`, `reverse_payment`, `create_official_receipt`, fee-change approve/reject, expense submit/approve/pay/reverse, recurring generate, faculty entitlement/payout/reverse.

| Path | Trust | B4 control |
| --- | --- | --- |
| Finance views → services | Authenticated + role | Unchanged; B1–B3 authZ preserved |
| Model `save()` | Application | Payment/Receipt/FeeChange/FC payout + **ExpensePayment** freeze |
| Django admin | Staff + business role | add/delete False; **change False** (B4) |
| `QuerySet.update` | Trusted code / tests | Residual — not application runtime on financial models |
| Raw SQL | DBA / ops | Residual — not present in apps/ |
| Management commands | None for finance mutations | N/A |
