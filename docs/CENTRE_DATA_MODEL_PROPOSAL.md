# Centre Data Model Proposal (P018-CF-A)

**Status:** Proposed schema only. **Not implemented.** No migrations.
**Parent:** `docs/CENTRE_FOUNDATION_SPECIFICATION.md`
**Placement recommendation:** `apps.core` (Open D-CF-01)
**Approved preserved rules:** EX18; org-wide ExpenseCategory (C50–C51); no automatic financial backfill

All entities below are **candidates** unless labeled otherwise.

---

## 1. Placement

**Recommended home:** `apps.core` for `Centre` and `UserCentreMembership`.

| Alternative | Why not preferred |
| --- | --- |
| New `apps.centres` | Acceptable with explicit app-creation approval |
| `apps.finance` | Centre is cross-cutting org infrastructure |
| `apps.accounts` | User stays role-focused; membership can FK User without owning Centre |
| `common/` | No migrations; helpers only |

Future `finance.Expense.centre` would FK to `core.Centre` with **PROTECT**.

Do not add a multi-tenant `Organization` model for R1.

---

## 2. Centre — candidate model

### 2.1 Field inventory

| Field | Type | Max | Required | Null | Default | Validation / notes |
| --- | --- | --- | --- | --- | --- | --- |
| id | BigAutoField PK | — | yes | no | auto | Durable FK target |
| code | CharField | 16 (prop.) | yes | no | — | Normalize: trim → upper → `^[A-Z0-9_-]{2,16}$` (Open D-CF-03); org-wide unique |
| name | CharField | 120 | yes | no | — | Trim; reject empty/whitespace; CI unique org-wide (Open D-CF-02) |
| address | CharField or TextField | 255 / text | Open D-CF-06 | blank OK prop. | `""` | Operational address; not GST registered-office proof |
| city | CharField | 80 | Open | blank OK | `""` | |
| state | CharField | 80 | Open | blank OK | `""` | |
| postal_code | CharField | 16 | Open | blank OK | `""` | Indian PIN optional |
| phone | CharField | 20 | Open | blank OK | `""` | Soft format; do not invent E.164 mandate |
| email | EmailField | 254 | Open | blank OK | `""` | Optional contact |
| is_active | BooleanField | — | yes | no | `True` | Soft deactivate |
| created_by | FK User SET_NULL | — | no | yes | null | Actor |
| updated_by | FK User SET_NULL | — | no | yes | null | Actor |
| created_at | DateTimeField | — | yes | no | auto_now_add | Immutable create time |
| updated_at | DateTimeField | — | yes | no | auto_now | |

**Not recommended for R1 foundation without separate approval:** GSTIN, geo coordinates, timezone per centre, logo per centre, cost-centre accounting codes, hierarchical parent centres, multi-tenant org FK.

### 2.2 Constraints and indexes (Proposed)

| Name (illustrative) | Definition |
| --- | --- |
| `core_centre_code_uniq` | Unique on normalized `code` |
| `core_centre_name_ci_uniq` | `UniqueConstraint(Lower("name"))` |
| `core_centre_active_name_idx` | Index (`is_active`, `name`) |
| `core_centre_active_code_idx` | Optional Index (`is_active`, `code`) |

SQLite vs PostgreSQL `Lower()` Unicode caveats same as ExpenseCategory.

### 2.3 Mutability

| Attribute | Proposed |
| --- | --- |
| name | Editable; future expenses keep `centre_name_snapshot` |
| code | Prefer immutable after first financial reference (Open D-CF-04) |
| contact/address | Editable |
| is_active | Lifecycle only |

Illustrative codes only (do **not** seed): `ATP` — Anantapuramu; `BLR` — Bengaluru (not assumed operational).

---

## 3. UserCentreMembership — candidate model

| Field | Type | Required | Null | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| id | BigAutoField | yes | no | auto | |
| user | FK User CASCADE or PROTECT | yes | no | — | Prefer **PROTECT** if soft-deactivate users; Open |
| centre | FK Centre **PROTECT** | yes | no | — | Never CASCADE delete centre |
| is_active | Boolean | yes | no | `True` | Soft revoke |
| is_default | Boolean | Open D-CF-21 | no | `False` | At most one default per user if approved |
| assigned_by | FK User SET_NULL | no | yes | null | |
| assigned_at | DateTime | yes | no | auto_now_add or set on assign | |
| updated_by | FK User SET_NULL | no | yes | null | |
| updated_at | DateTime | yes | no | auto_now | |

### 3.1 Constraints and indexes (Proposed)

| Name (illustrative) | Definition |
| --- | --- |
| `core_usercentremembership_user_centre_uniq` | Unique (`user`, `centre`) |
| `core_ucm_user_active_idx` | Index (`user`, `is_active`) |
| `core_ucm_centre_active_idx` | Index (`centre`, `is_active`) |

### 3.2 Cardinality

- One user → many centres (Open D-CF-15; recommend allow)
- One centre → many users
- Soft revoke preserves row; reactivation reuses same PK

### 3.3 Optional history model

`UserCentreMembershipEvent` (append-only) is **optional** for CF-B2 (Open D-CF-20). If deferred, rely on membership row + log-only audit + assignment actors.

---

## 4. What not to add in foundation

- Centre FK on `ExpenseCategory`
- Per-centre category uniqueness
- Centre FK on Enquiry / Admission / Payment / Receipt / FeeFollowUp (no automatic backfill)
- Organization / Tenant model
- Hard-delete APIs

---

## 5. Future Expense fields (P018-B2 — not CF)

| Field | Proposal |
| --- | --- |
| centre | FK Centre PROTECT, required |
| centre_name_snapshot | CharField — required at submit |
| centre_code_snapshot | CharField — recommended |
| category | FK ExpenseCategory PROTECT |
| category_name_snapshot | CharField — required (already mandated) |

---

## 6. ER sketch (Proposed)

```text
User 1──* UserCentreMembership *──1 Centre
Centre 1──* Expense (future)
ExpenseCategory 1──* Expense (future)   # org-wide categories
```

No Expense or membership tables created in CF-A.

---

## 7. Migration dependency sketch (Proposed)

After acceptance and placement approval:

1. `core.0001_centre` (or next available core migration — currently **none**)
2. `core.0002_user_centre_membership` (depends on Centre + `AUTH_USER_MODEL`)
3. Later `finance.00xx_expense…` depends on Centre migration

Do not reserve finance migration numbers for Centre. Do not generate migrations in CF-A.

---

## 8. Rollback implications

Reversing Centre migrations after memberships/expenses exist is destructive. Foundation acceptance should occur before Expense FKs. Never execute destructive rollback on shared databases.
