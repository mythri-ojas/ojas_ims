# P021-B2 Role / Action Permission Matrix

Source: `common/permissions.py` (unchanged role sets; dashboard/admin/object enforcement added).

| Action | DIR | ADM | MGR | FIN | COU | CRD | REC | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Operations Dashboard open | Y | Y | Y | Y | Y | Y | Y | Requires valid domain role via `can_access_operations_dashboard` |
| Dashboard enquiry PII tables | Y | Y | Y | Y | Y | Y | Y | Gated by `can_view_enquiries` |
| Dashboard expense overview | Y | Y | Y | Y | N | N | N | Existing expense helpers |
| Expense list/detail/mutate | Y | Y | Y | Y | N | N* | N | Scoped queryset; *coordinator remains object-partial via centre helpers where approved |
| Django admin Payment/Receipt | staff+pay view | | | | | | | `is_staff` alone insufficient |
| Django admin Expense | staff+expense view | | | | | | | Counsellor staff denied |
| User.role / is_staff elevation | superuser | | | | | | | Non-superuser staff: readonly |

No new roles. No permission expansion.
