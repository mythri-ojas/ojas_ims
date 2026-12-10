# P021-B2 — Role-Based and Object-Level Authorization

**Phase:** P021-B2 / P021-B2A  
**Decisions:** C101 (implementation), C102 (acceptance)  
**Baseline:** P021-B1/B1A `1e13b10…`  
**Schema:** no migration (remains `accounts.0002` / `finance.0022`)  
**Production:** NOT AUTHORIZED  

## Findings remédiated

| ID | Correction |
| --- | --- |
| F-AUTHZ-01 | Operations Dashboard requires `can_access_operations_dashboard`; enquiry/admission/batch PII and KPIs gated by domain helpers |
| F-ADM-01 | Finance ModelAdmins require matching `common.permissions` view helpers in addition to `is_staff`; add/delete remain False |
| F-OBJ-01 (B2) | Expense mutate/download routes resolve via `get_scoped_expenses` + `@role_required(can_view_expenses)` |

## Deferred

F-AUTHZ-02 → B3 · F-HDR-02 / F-LOG-01 → B6 · F-FIN-02 → B4 · broader payment/receipt Centre IDOR → B3

## Authorization requirements (AZ01–AZ35)

Adopted where compatible: authentication ≠ authorization; domain helpers authoritative; `is_staff` ≠ business permission; object resolution via scoped querysets; no permission expansion; production unauthorized.

## Helper

`can_access_operations_dashboard(user)` — OR of existing domain view helpers (no new roles).
