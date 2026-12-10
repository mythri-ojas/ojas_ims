# P021-B2 Object Authorization Inventory

## Remediated (B2)

| Route family | Resolution |
| --- | --- |
| `expense_edit` / submit / approve / reject / withdraw / reopen / cancel | `get_scoped_expenses(user)` via `_scoped_expense_or_404` |
| `expense_attachment_upload` / `remove` / `download` | Scoped expense + attachment bound to expense pk |
| `expense_payment_create` / `reverse` | Scoped expense + `@role_required(can_view_expenses)` |

Unauthorized cross-role or out-of-scope requests return **403** (role) or **404** (scoped miss).

## Deferred to B3

Payment/receipt/fee-change Centre-sliced object isolation residual (F-OBJ-01 remainder / F-AUTHZ-02).
