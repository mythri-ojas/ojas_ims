# P021-B3 — Centre Isolation and Financial Reporting Security Specification

**Decisions:** C103 (implement), C104 (accept)  
**Baseline:** P021-B2/B2A `9a6050dfa6b2f8fe39bdcdd4977ad19a9d9626d9`  
**Schema:** unchanged (`accounts.0002`, `finance.0022`)  
**Production:** NOT AUTHORIZED  

## Requirements adopted

CS01–CS40 adopted where compatible with accepted Centre Foundation and unified finance architecture. No permission expansion. No student Centre backfill. No financial schema changes.

## Remediation summary

| Finding | Correction |
| --- | --- |
| **F-AUTHZ-02** | `centre_select` and `centre_membership_set_default` require `@role_required(can_use_centre_selector)`. Set-default resolves memberships without leaking foreign memberships (404). |
| **F-OBJ-01 (Centre remainder)** | Recurring expense object routes resolve through `get_scoped_recurring_expenses`. Expense/FC routes remain scoped from B2. Student Payment/Receipt Centre-sliced object isolation remains **unavailable** under FI17 (no Centre FK; no backfill). |

## Architecture contracts

- Session Centre preference (`ojasims.selected_centre_id`) is convenience only; `resolve_selected_centre_id` / `set_selected_centre` revalidate membership.
- Unified finance uses GET `uf_centre` / `centre` with fail-closed unauthorized selection (`CentreScopeMode.NONE`).
- Independent domain permissions preserved; incompatible student+Centre combined metrics unavailable.
- Genuine zero remains distinct from RESTRICTED / UNAVAILABLE.

## Deferred

F-FIN-01, F-FIN-02, F-FILE-01, F-PG-01, F-HDR-02, F-LOG-01 → B4–B6.  
UF-DIFF-RP deferred. Student Centre attribution deferred.
