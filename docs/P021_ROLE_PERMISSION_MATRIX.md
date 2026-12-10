# P021 Role Permission Matrix (P021-A)

**Source of truth:** `common/permissions.py` + domain helpers (expense/FC/unified finance).  
**Roles (actual):** ADMIN, MANAGER, FINANCE, COUNSELLOR, COORDINATOR, DIRECTOR, RECEPTIONIST.  
**Aliases:** Accountant → `FINANCE` in specs.  
**Superuser:** treated as ADMIN via `get_user_role`.  
**`is_staff`:** Django admin only — not a business permission.

Legend: **Y** allowed · **N** denied · **P** partial/object-scoped · **—** N/A · **L** login-only (no role check)

| Module / action | DIR | ADM | MGR | FIN | COU | CRD | REC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Dashboard open | Y | Y | Y | Y | Y | Y | Y |
| Dashboard finance widgets | Y | Y | Y | Y | Y* | Y* | Y* |
| Enquiry view | Y | Y | Y | Y | Y | Y | Y |
| Enquiry manage | Y | Y | Y | N | Y | Y | Y |
| Enquiry convert/close statuses | Y | Y | Y | N | N | N | N |
| Course view | Y | Y | Y | Y | Y | Y | Y |
| Course manage | Y | Y | Y | N | Y | Y | Y |
| Course fee manage | Y | Y | N | N | N | N | N |
| Faculty view | Y | Y | Y | Y | Y | Y | Y |
| Faculty manage | Y | Y | Y | N | N | Y | N |
| Batch view | Y | Y | Y | Y | Y | Y | Y |
| Batch manage | Y | Y | Y | N | N | Y | N |
| Batch cancel | Y | Y | Y | N | N | N | N |
| Admission view | Y | Y | Y | Y | Y | Y | Y |
| Admission manage | Y | Y | Y | N | N | Y | N |
| Admission cancel | Y | N | N | N | N | N | N |
| Collect payment | Y | Y | N | Y | N | N | N |
| Reverse payment | Y | N | N | N | N | N | N |
| View receipts | Y | Y | Y | Y | Y | Y | Y |
| Print/PDF receipts | Y | Y | N | Y | N | N | N |
| Fee change request | N | N | N | N | Y | N | N |
| Fee change approve | Y | Y | N | N | N | N | N |
| Fee dues view | Y | Y | Y | Y | Y | Y | Y |
| Fee schedule configure | Y | Y | N | N | Y | N | N |
| Fee schedule review resolve | Y | Y | N | N | N | N | N |
| Fee follow-up view/create | Y | Y | Y | Y | Y | N† | N† |
| Fee follow-up assign/closure decide | Y | Y | Y | N | N | N | N |
| Expense view/manage (Centre-scoped) | Y | Y | Y | Y | N | P | N |
| Expense approve (no self) | Y | Y | N‡ | N‡ | N | N | N |
| Expense pay / reverse | per expense matrix | | | | | | |
| Faculty compensation view/pay | per FC matrix | | | | | | |
| Unified finance reports | OR of domain perms | | | | | | |
| Centre master / memberships | Director/Admin (+ approved) | | | | | | |
| Django admin | `is_staff` | | | | | | |

\* Payment-detail roles drive finance widgets; reception/counsellor see student-capable data but not expense/FC domains.  
† Follow-up view set is DIR/ADM/MGR/COU/FIN only (not Coordinator/Receptionist).  
‡ Exact approve/pay sets: see `EXPENSE_*` / `FACULTY_*` helpers in `common/permissions.py` and domain matrices.

## Gaps (post P021-B2)

1. ~~Dashboard lacks role_required~~ — **remediated** (`can_access_operations_dashboard` + domain-gated PII).  
2. ~~Admin model editing via is_staff alone~~ — **remediated** for finance ModelAdmins (business view helpers). DB immutability residual → B4.  
3. Template/sidebar visibility is **not** authorization (unchanged principle).  
4. Centre selection helpers / broader object Centre isolation → **B3** (F-AUTHZ-02 / F-OBJ-01 remainder).
