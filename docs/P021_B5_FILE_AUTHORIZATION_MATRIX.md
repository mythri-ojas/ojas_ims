# P021-B5 — File Authorization Matrix

| Action | Director | Admin | Finance | Manager (Centre) | Counsellor | Anonymous |
| --- | --- | --- | --- | --- | --- | --- |
| View expense + download attachment (own Centre) | Y | Y | Y | Y (scoped) | N (403) | N |
| Cross-Centre attachment download | Y | Y | scoped | N (404) | N | N |
| After membership revoke | — | — | — | subsequent 404 | — | — |
| Receipt HTML view | Y* | Y* | Y* | per payment-view matrix | may view if payment-view | N |
| Receipt print / PDF | Y | Y | Y | N† | N (403) | N |

\* `can_view_receipts` ≡ `can_view_payment_details`  
† Manager print not in `RECEIPT_PRINT_ROLES`

Object-level: attachment must match expense PK and `is_active=True`.
Centre-level: `_scoped_expense_or_404`.
No permission expansion in B5.
