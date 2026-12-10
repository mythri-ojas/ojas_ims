# Centre Authorization & Permission Matrix (P018-CF-A)

**Status:** Architecture proposal. **No centre permission helpers or views implemented.**
**Parent:** `docs/CENTRE_FOUNDATION_SPECIFICATION.md`
**Repository role fact:** Accountant ⇒ existing `User.Role.FINANCE` (C26). Superuser maps to Admin in `get_user_role`.

Recommendations below are **not approved**. Open IDs: D-CF-*.

---

## 1. Principles

1. Hiding a button is not authorization — enforce on the server.
2. Authorization = authentication ∩ module permission ∩ operation permission ∩ centre scope ∩ lifecycle.
3. Fail closed for centre-dependent features.
4. Do not infer membership from branding, email, username, or existing financial rows.
5. Do not grant org-wide centre access from `is_staff` alone.
6. Do not automatically grant Admin org-wide centre access without explicit approval (D-CF-11).
7. Existing non-centre modules keep their approved access rules until separately scoped.
8. Preserve B19/P021: application checks do not stop privileged ORM/SQL.

---

## 2. Existing roles (repository fact)

| Role code | Label |
| --- | --- |
| DIRECTOR | Director |
| ADMIN | Administrator |
| MANAGER | Manager |
| FINANCE | Finance (Accountant in expense wording) |
| COUNSELLOR | Counsellor |
| COORDINATOR | Coordinator |
| RECEPTIONIST | Receptionist |

---

## 3. Proposed centre-management matrix (master data)

| Operation | Director | Admin | Manager | Accountant | Counsellor | Other | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| View Centre Master | Y | Y | Open | Open | N | N | D-CF-07 |
| Create centre | Y | Y* | N | N | N | N | *Admin scope Open D-CF-11 |
| Edit centre | Y | Y* | N | N | N | N | |
| Deactivate / reactivate | Y | Y* | N | N | N | N | D-CF-08 |
| Assign membership | Y | Y* | N | N | N | N | D-CF-16–18 |
| Revoke / reactivate membership | Y | Y* | N | N | N | N | D-CF-19 |
| Set user default centre | Y | Y* / self Open | self Open | self Open | N | N | D-CF-21 |
| View all memberships | Y | Y* | N | N | N | N | |
| Org-wide centre reports | Y | Open | N | N | N | N | D-CF-31 |

**Candidate recommendation (not approved):** Director + Admin manage centres and memberships with **organization-wide** manage authority for bootstrap and R1 scale; Manager/Accountant may **view** centres they belong to only (or no Centre Master UI until needed).

---

## 4. Proposed operational centre-scope matrix (future expenses)

Applies only after Expense module exists. Centre Foundation must deliver the helpers first.

| Capability | Director | Admin | Manager | Accountant | Counsellor |
| --- | --- | --- | --- | --- | --- |
| Org-wide centre access (all centres) | Recommend Y (D-CF-10) | Open D-CF-11 | N | N | N |
| Access via active membership | Y | Y | Y | Y | N for expenses |
| Create expense in authorized centre | per EX03 | per EX03 | per EX03 | per EX03 | N |
| Approve expense | per EX04 | per EX04 | N | N | N |
| Pay expense | per EX08 | per EX08 | N | Y | N |
| View expense outside membership | only if org-wide | only if org-wide | N | N | N |

Counsellor remains out of expense create/approve/pay per C49 unless a later decision changes EX03/EX30.

---

## 5. Self-assignment and escalation (Proposed)

| Rule | Recommendation |
| --- | --- |
| Self-assign to a new centre | Deny for Manager/Accountant; Director/Admin Open D-CF-17 |
| Assign users outside assigner’s centres | Deny unless org-wide manage grant |
| Assign Director privileges via membership | Membership does not change role; roles stay on User |
| Bootstrap first centre | Org-wide centre-manage roles may create centre + memberships without prior membership (D-CF-26) |

---

## 6. Scope resolution helpers (Proposed names)

Follow `common.permissions` style (do not implement in CF-A):

| Helper | Intent |
| --- | --- |
| `can_view_centres(user)` | Centre Master list visibility |
| `can_manage_centres(user)` | Create/edit/lifecycle |
| `can_manage_centre_memberships(user)` | Assign/revoke |
| `get_authorized_centre_ids(user)` | Active membership centres + org-wide grant |
| `can_access_centre(user, centre)` | Single-centre check |
| `require_centre_access(user, centre)` | Raise PermissionDenied if not |
| `user_has_org_wide_centre_access(user)` | Explicit grant helper |
| `scope_queryset_by_centre(qs, user, field="centre_id")` | Fail-closed filter |

**Fail-closed cases:** anonymous; inactive user; inactive membership; inactive centre (for new work); unknown id; revoked membership; stale session selection.

**Historical read:** may allow inactive centre visibility for records the user is still entitled to see (Open D-CF-09) — must not imply create/approve rights.

---

## 7. Centre selection experience (Proposed)

| Situation | Behavior |
| --- | --- |
| One authorized centre | Implicit; no selector required |
| Multiple centres | Selector; server validates every POST |
| Org-wide roles | Optional “All Centres” for reporting (D-CF-23) |
| Default preference | Optional `is_default` membership (D-CF-21) |
| Session selection | Convenience only; re-check membership each request |
| Stale selection after revoke | Clear and deny; force reselect |
| localStorage | UI only — never trust for authz |

Expense forms (future) should post an explicit `centre` id checked server-side.

---

## 8. Users without membership

| Module class | Behavior |
| --- | --- |
| Existing non-centre modules (enquiry, admission, payment, …) | Preserve approved access |
| Centre Master manage | Allowed for bootstrap roles even without membership |
| Centre-dependent expense features | Fail closed with message: “No authorized centre. Contact Director/Admin.” |
| Silent default assignment | **Forbidden** |

---

## 9. Django admin / superuser

| Concern | Proposal |
| --- | --- |
| Superuser | Maps to Admin in helpers today; still require explicit centre policy — do not treat as invisible bypass for financial centre scope |
| Centre admin | Prefer read-only diagnostic admin (mirror ExpenseCategory) once implemented |
| Membership admin | Prefer staff UI services; restrict raw admin mutations |
| Bulk delete | Forbid |

---

## 10. Unauthorized attempt handling

- Return 403 / login redirect consistent with `role_required`
- Do not leak existence of unauthorized centres in search where avoidable
- KPI counts must use scoped aggregates only
- Downloads/exports must apply the same scope as on-screen lists

---

## 11. Compatibility note

Expense Category Master permissions (C50) remain **organization-wide** and independent of centre membership. Category manage/view does not grant expense centre scope, and centre membership does not grant category manage rights.
