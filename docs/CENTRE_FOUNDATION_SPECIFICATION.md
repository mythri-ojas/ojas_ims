# Centre Foundation Specification (P018-CF-A)

**Task:** OjasIMS-R1-P018-CF-A
**Status:** Architecture accepted (C52–C53). **Implemented under P018-CF-B1…BA (C54).**
**Prerequisite:** P018-B1A ACCEPTED (C51) — Expense Category Master.
**Parent expense architecture:** EX18 / C49; D-P018-05 / C50 (Centre Foundation before P018-B2).
**Evidence:** `docs/verification/p018-cf-a/`
**Related:** `CENTRE_DATA_MODEL_PROPOSAL.md`, `CENTRE_AUTHORIZATION_PERMISSION_MATRIX.md`, `CENTRE_FOUNDATION_IMPLEMENTATION_PLAN.md`

This document distinguishes:

| Label | Meaning |
| --- | --- |
| **Approved (preserved)** | EX18, org-wide ExpenseCategory, C50–C51 boundaries — do not reopen |
| **Repository fact** | Verified in current Django code |
| **Proposed** | Architecture recommendation — not approved for implementation |
| **Open (D-CF-*)** | Business decision awaiting explicit approval |

---

## 1. Purpose

Introduce a durable, database-backed **Centre Foundation** so future Expense transactions can satisfy **EX18** (authorized centre/location association) without treating shell branding as security.

P018-CF-A ends at documentation. **No models, migrations, helpers, views, seeds, or centre records.**

---

## 2. P018-B1A checkpoint (verified)

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `f2862bcb9a4c534dbd104ef731db3b1edf9161c6` |
| Message | `feat(finance): implement and verify expense category master` |
| Working tree at CF-A start | Clean |
| Remote | `origin/feature_1` ahead **1** (not pushed) |
| Latest finance migration | `0014_expense_category` |
| P018-A ARC | 45 / 0 / 0 |
| P018-B1A scenarios | 130 / 0 / 0 |
| B1A regression | **727 passed** |
| Category ORM | 4 / 5 / 5 / 5 / 5 |
| Dashboard ORM | 22 / 25 / 25 / 25 / 25 |
| Browser | 56 / 0 overflow |
| Production safety | Preserved |

If any of the above were missing, CF-A would STOP. They were verified before this architecture pack.

---

## 3. Approved boundaries (must preserve)

1. `ExpenseCategory` remains **organization-wide**.
2. Category uniqueness remains organization-wide (no centre FK on categories).
3. Centre Foundation **must precede** P018-B2.
4. Future Expense records **require** centre association (EX18).
5. Existing admissions, payments, and receipts must **not** be automatically reassigned to centres.
6. Anantapuramu branding is **not** an authorization boundary.
7. No production category seeds (unchanged).
8. No Expense transaction implementation in CF phases.

---

## 4. Repository assessment (facts)

### 4.1 Apps and placement landscape

Installed domain apps: `accounts`, `core`, `courses`, `faculty`, `batches`, `enquiries`, `admissions`, `finance`, `certificates`, `reports`, `audit`.

`common/` is a shared helper package (not in `INSTALLED_APPS`): permissions, branding, choices, validators, pagination, money.

### 4.2 No Centre infrastructure today

- No `Centre`, `Location`, `Branch`, `Campus`, `Organization`, or `UserCentre` models.
- No centre fields on `accounts.User`.
- No centre-scoped queryset helpers in `common.permissions`.
- No custom middleware or context processors for centre scope.
- `apps.audit` remains empty (log-only `emit_*_audit` in finance services).
- In-app user administration does not exist (`accounts/views.py` stub); users are managed via Django admin.

### 4.3 Branding versus authorization

- `common.branding.centre_label = "Anantapuramu"` drives sidebar display.
- Receipt face uses approved contact locality **Ananthapur** (C32) — intentionally separate spelling.
- `Receipt.centre_name_snapshot` copies branding text at issuance — **not** a durable Centre FK.
- Docs already state branding ≠ security (D-P018-05 / C50).

### 4.4 Authorization pattern today

- Authentication via Django sessions.
- Module/operation checks via `get_user_role` + role sets + `role_required`.
- Superuser maps to Admin role for permission helpers.
- Almost no object-level scoping (exception: some fee-follow-up assignee checks).
- Sidebar hiding is not authorization; server views must continue to enforce checks.

### 4.5 Single-organization application

Repository evidence shows one institute product for Mythri Ojas Technologies Pvt Ltd. **No multi-tenant Organization model exists or is required for R1** unless separately approved.

---

## 5. Recommended application placement (Proposed — D-CF-01)

| Option | Assessment |
| --- | --- |
| A. `common/` | Reject — helpers only; no migrations; not installed |
| B. Organization-related app | None exists |
| C. Dedicated `apps.centres` (or similar) | Viable if explicit app-creation approval granted |
| D. `apps.finance` | Weak for the master — Centre is org infrastructure reused beyond expenses |
| E. `apps.core` | **Recommended** — baseline already places institute profile/settings in `core`; cross-module reuse without new app |

**Recommendation:** Place `Centre` and `UserCentreMembership` in **`apps.core`** with first migrations under `core`. Put scope helpers in **`common.permissions`** (and optionally thin `apps.core.centre_*` services) following existing patterns. Keep FKs from future `finance.Expense*` into `core.Centre`.

Do **not** create the app or models in P018-CF-A.

---

## 6. Proposed Centre capabilities

### 6.1 Identification

- Internal `id` (BigAutoField) is the durable FK target.
- Required unique **code** (normalized) for human reference — e.g. illustrative `ATP` for Anantapuramu (not created here).
- Required unique **name** with organization-wide case-insensitive uniqueness.
- Recommend code immutable after first financial reference (Open D-CF-04); name editable with historical snapshots on future expenses.

### 6.2 Lifecycle

Create → Edit → Deactivate → Reactivate. **No operational hard delete.**

Proposed deactivation effects (Open D-CF-08/09 for financial nuances):

| Concern | Proposed |
| --- | --- |
| New expense creation | Block when centre inactive |
| New memberships | Block when centre inactive |
| Existing memberships | Remain for history; mark inactive or leave as-is per D-CF-19 |
| Approval/payment of existing obligations | **Open** — do not silently decide |
| Historical viewing | Allow for authorized historical access roles |

### 6.3 Membership

Users may belong to multiple centres; centres may have many users. Unique `(user, centre)` pair. Active flag for soft revoke. Assignment metadata (`assigned_by`, timestamps). Optional default centre preference (Open D-CF-21).

Append-only membership history is **optional** for R1 foundation (Open D-CF-20); durable membership row + actor metadata may suffice initially if revocation is soft.

### 6.4 Authorization intersection

Every centre-scoped operation must satisfy:

1. Authenticated user
2. Existing module permission
3. Existing operation permission
4. Authorized centre scope (membership or explicit org-wide grant)
5. Applicable record lifecycle

Fail closed on missing/revoked/invalid centre.

### 6.5 Compatibility with existing modules

Enquiry, course, faculty, batch, admission, payment, receipt, fee schedule/installment/follow-up, expense category, and dashboard **remain non-centre-scoped** in CF foundation unless separately approved.

Users without centre membership retain existing module access; **centre-dependent** features fail closed with clear messaging. Do not silently assign a default centre.

---

## 7. Expense integration contract — **exercised by P018-B2/B2A (C56)**

**P018-B2** implements this contract against live `Expense` rows (`finance.0015`):

- `Expense.centre` FK → Centre with **`on_delete=PROTECT`**
- **`centre_name_snapshot`** + **`centre_code_snapshot`**
- **`Expense.category` PROTECT** + **`category_name_snapshot`** (+ code snapshot) (C50/C51)
- Centre association required; inactive centre not eligible for new expenses
- Authorization on create/edit/submit/view/attachments via centre scope helpers (**approve/pay/reverse — B3/B4, not started**)
- Open: D-CF-27 centre mutability after submit/approve; D-CF-09/19 historical access after membership revocation

---

## 8. Historical preservation

| Event | Proposed handling |
| --- | --- |
| Centre rename | Update master; historical expenses keep snapshots |
| Centre code change | Prefer forbid after financial use; else snapshot |
| Deactivation | Soft; PK preserved |
| Membership revoke | Soft inactive; do not erase assignment evidence |
| User deactivate | Does not delete membership rows |
| Financial attribution | Never rewrite centre snapshots on historical expenses |

Distinguish current authorization from historical actor/centre identity and display snapshots.

---

## 9. Audit architecture (Proposed)

Follow finance conventions:

- Durable evidence on Centre / membership rows (actors + timestamps).
- Optional log-only `emit_centre_audit` / `emit_centre_membership_audit` — **not** immutable transactional history (B19/P021).
- Do **not** invent a generic audit framework or new audit tables without separate approval.
- Cover create/update/activate/deactivate, assign/revoke/reactivate membership, default-centre changes.
- Unauthorized attempts: prefer existing HTTP 403 / logging; no fabricated durable “denied” ledger unless approved.

---

## 10. Security threat assessment (summary)

| Threat | Mitigation (Proposed) |
| --- | --- |
| Cross-centre leakage | Server-side scope on every queryset/KPI/export |
| IDOR / forged centre id | `require_centre_access` before mutations/reads |
| Unauthorized switching | Re-resolve membership each request; ignore stale session |
| Privilege escalation via assignment | Restrict who may assign; no self-escalation; Dir/Admin policy Open |
| Consolidated reporting abuse | Org-wide reports only for explicitly authorized roles |
| Admin bypass | Read-only or tightly controlled Django admin |
| ORM/SQL bypass | Preserve B19/P021 honesty — app checks ≠ DB privileges |

Frontend selectors and `localStorage` are **never** authorization sources.

---

## 11. Proposed UI (design only)

Reuse OjasIMS navy/teal tokens, Plus Jakarta Sans / Inter, Bootstrap 5.3, Bootstrap Icons, existing register/KPI/filter/pagination patterns.

**Centre Master:** Total/Active/Inactive KPIs; search; status filters; page size 20; add/edit; activate/deactivate confirm; detail with assigned users.

**Membership:** Prefer manage from Centre detail (simplest). Optional later link from Django admin user change. No dedicated mega-workspace required for R1 foundation.

**Navigation:** Avoid sidebar explosion — propose Settings/Admin-style placement or a single **Centres** link visible only to centre-manage roles (Open D-CF-30). Do not place under Expenses alone (Centre is cross-cutting).

Viewports for future acceptance: 320, 375, 390, 768, 1024, 1440, 1920.

---

## 12. ORM performance (Proposed)

- Index memberships on `(user, is_active)` and `(centre, is_active)`.
- Resolve authorized centre id set **once per request** (or request-local cache).
- Filter with `centre_id__in=…` or `Exists` subqueries — never load all rows then filter in Python.
- Apply scope **before** aggregates/KPIs/exports.
- Use `select_related` / `prefetch_related` for register/detail.
- Verify at representative N centres × M users; preserve P017 dashboard query budgets when wiring later.

---

## 13. Initial centre bootstrap (Proposed — D-CF-25/26)

**Safest recommendation:** Empty Centre Master (no automatic Bengaluru). Explicitly create **Anantapuramu** only after approved seed decision **or** via Director/Admin UI on first use.

**Deadlock avoidance:** Until at least one centre and one membership exist, centre-scoped modules fail closed, but Centre Master manage roles (recommended Director + Admin with org-wide manage) can create the first centre and assign memberships **without** requiring prior membership (bootstrap exception documented in matrix).

Do not create records in CF-A.

---

## 14. PostgreSQL concurrency plan (future)

Document only — Neon not accessed:

- Concurrent duplicate centre name/code creation
- Concurrent duplicate membership assignment
- Revocation during authorized operation
- Deactivation during financial operation
- Concurrent default-centre changes
- Transaction rollback

SQLite CF acceptance will not certify PostgreSQL concurrency.

---

## 15. Stop condition

P018-CF-A stops at architecture documentation. Wait for:

1. Architecture acceptance of this pack
2. Approval of mandatory D-CF decisions for CF-B1
3. Explicit schema authorization

Then — and only then — start **P018-CF-B1**. Do not start P018-B2 from this task.
