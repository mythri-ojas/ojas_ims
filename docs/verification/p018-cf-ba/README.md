# P018-CF-BA — Consolidated Centre Foundation Acceptance

**Result:** **P018-CF COMPLETE** (authorized scope)
**Decisions:** C52 (architecture), C53 (D-CF-01…32 auto-accepted), C54 (foundation complete)
**Placement:** `apps.core`
**Migrations:** `core.0001_centre`, `core.0002_user_centre_membership`

---

## 1. Previous checkpoint

| Item | Actual |
| --- | --- |
| Parent | `f2862bc` P018-B1A |
| B1A regression | 727 passed |
| CF-A docs | Present (uncommitted at start) |

## 2. Automatically approved D-CF decisions (C53)

All D-CF-01…32 recommendations from `CENTRE_FOUNDATION_IMPLEMENTATION_PLAN.md` accepted as documented under autonomous authorization. Highlights:

| ID | Approved option |
| --- | --- |
| D-CF-01 | `apps.core` |
| D-CF-02 | Org-wide CI unique name |
| D-CF-03 | `^[A-Z0-9_-]{2,16}$` uppercased |
| D-CF-05/06 | Required code/name/active/actors; optional address block |
| D-CF-07/10/11/16 | Director + Admin manage / org-wide |
| D-CF-08 | Soft deactivate; block new memberships |
| D-CF-25 | Empty master; no Bengaluru seed |
| D-CF-29 | No automatic financial backfill |
| D-CF-30 | Dedicated Centres sidebar link |
| D-CF-27/28 | Recorded for P018-B2 only (not implemented) |

## 3. Schema inventory

### Centre (`core.0001_centre`)

id, code(16), name(120), address, city, state, postal_code, phone, email, is_active, created_by, updated_by, created_at, updated_at.

Constraints: `core_centre_name_ci_uniq`, `core_centre_code_uniq`.
Indexes: `core_centre_active_name_idx`, `core_centre_active_code_idx`.

### UserCentreMembership (`core.0002_user_centre_membership`)

id, user PROTECT, centre PROTECT, is_active, is_default, assigned_by, assigned_at, updated_by, updated_at.

Constraint: `core_ucm_user_centre_uniq`.
Indexes: `core_ucm_user_active_idx`, `core_ucm_centre_active_idx`.

## 4. Authorization helpers

`can_view_centres`, `can_manage_centres`, `can_manage_centre_memberships`, `user_has_org_wide_centre_access`, `get_authorized_centre_ids`, `can_access_centre`, `require_centre_access`, `scope_queryset_by_centre`, session selection with revalidation (`centre_select`).

Membership alone does **not** grant expense approve/pay/reverse permissions.

## 5. Compatibility

Unscoped modules (dashboard, enquiry, admissions, payments, receipts, fee dues, expense categories) remain role-based and are **not** centre-filtered. Users without memberships retain those accesses.

ExpenseCategory remains organization-wide (no centre FK).

## 6. Future Expense contract (documented only)

- `Expense.centre` PROTECT + name/code snapshots
- `Expense.category` PROTECT + `category_name_snapshot`
- Validate centre authz on create/edit/approve/pay/reverse
- Scope before aggregation
- **Not implemented in CF**

## 7. Regression

| Item | Actual |
| --- | --- |
| Previous | 727 |
| Collected / passed | **748 / 748** |
| Failed / skipped / errors | 0 / 0 / 0 |
| Django check | OK |
| makemigrations --check | No changes |

## 8. Browser

Centre register **7 widths**, overflow **0**, console errors **0**. Screenshots under `screenshots/`.

## 9. Production safety

ISSUANCE False · EXTERNAL False · VOID_READY True · SYNTHETIC False · activation/MOT blocked · Neon untouched · no operational centre/membership seeds · no EXP/MOT allocation · P018-B2 not started.

## 10. E2E A–L (summary)

| Workflow | Result |
| --- | --- |
| A Centre lifecycle | PASS |
| B Assign membership | PASS |
| C Multi-centre selection scope | PASS |
| D Unauthorized cross-centre | PASS |
| E Revoke + stale session clear | PASS |
| F Org-wide Dir/Admin without extra finance rights | PASS |
| G No membership keeps unscoped access | PASS |
| H Existing finance records unchanged | PASS (regression) |
| I ExpenseCategory org-wide | PASS |
| J B2 integration contract documented | PASS |
| K Responsive centre list | PASS |
| L Migrations additive | PASS (`0001`, `0002`) |

## 11. STOP

P018-CF complete for authorized scope. **Do not start P018-B2** without new overall authorization. Do not push/merge/deploy.
