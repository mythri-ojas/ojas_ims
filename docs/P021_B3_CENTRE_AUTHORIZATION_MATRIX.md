# P021-B3 — Centre Authorization Matrix

| Action | Director | Admin | Manager | FINANCE | Counsellor | No membership | Anonymous |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Centre master view/manage | Yes | Yes | No | No | No | No | No |
| Membership assign/revoke/reactivate | Yes | Yes | No | No | No | No | No |
| Centre selector (`can_use_centre_selector`) | Yes (org-wide) | Yes (org-wide) | If active membership | If active membership | If active membership | **No** | No |
| Set default (own membership) | Yes | Yes | Own only | Own only | Own only | No | No |
| Set default (other user) | Manage role | Manage role | No (404) | No (404) | No | No | No |
| Expense / FC / recurring object access | Org-wide Centre | Org-wide Centre | Membership Centres | Membership Centres | Domain denied | Empty scope | Deny |
| ORG_WIDE financial scope | Yes | Yes | No | No | No | No | No |
| ALL_AUTHORIZED financial scope | — | — | Membership set | Membership set | If domain+membership | NONE | Deny |
| Student Centre-sliced metrics | UNAVAILABLE (FI17) | UNAVAILABLE | UNAVAILABLE | UNAVAILABLE | Restricted/domain | — | Deny |

Route gates: `centre_select`, `centre_membership_set_default` → `can_use_centre_selector` (P021-B3 / F-AUTHZ-02).
