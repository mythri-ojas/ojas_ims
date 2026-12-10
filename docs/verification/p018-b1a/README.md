# P018-B1A — Expense Category Master Acceptance Checkpoint

**Task:** OjasIMS-R1-P018-B1A
**Result:** **ACCEPTED**
**Decision:** **C51**
**Scope:** Independent acceptance of P018-A architecture + P018-B1 Expense Category Master. No Centre Foundation. No P018-B2. No Expense transaction model.

---

## 1. Previous checkpoint verification

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| Parent HEAD (pre-commit) | `b230f9d7933ae0593890e0e8494c03d07d968bbe` |
| Message | `feat(dashboard): complete fee dues integration and finalize P017 acceptance` |
| P017-B4A regression baseline | **690 passed** |
| P018-A ARC01–ARC45 | **45 passed / 0 failed / 0 blocked** |
| P018-B1 reported regression | **712 passed** (690 + 22) |
| Dirty before B1A | Uncommitted P018-A docs + P018-B1 implementation |
| Working tree policy | Existing user changes preserved; no discard |

Commands inspected: `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, `git log -5 --oneline`, `git diff --check`, `git diff --stat`, untracked inventory.

---

## 2. Architecture acceptance (P018-A)

Re-verified `docs/verification/p018-a/README.md` ARC01–ARC45.

| Metric | Count |
| --- | --- |
| Passed | **45** |
| Failed | **0** |
| Blocked | **0** |

Confirmed P018-A was documentation-only before B1 (no expense schema in A). Architecture does **not** claim production readiness, existing centre-level security, PostgreSQL concurrency certification, expense payment functionality, or existing expense transaction records.

---

## 3. Business decision reconciliation (D-P018-01–05)

| ID | Approved answer (C50) | Implemented |
| --- | --- | --- |
| D-P018-01 | Use existing `apps.finance` | Yes — `ExpenseCategory` in finance |
| D-P018-02 | Director/Admin manage; Manager/Accountant view | Yes — `EXPENSE_CATEGORY_*_ROLES` |
| D-P018-03 | Org-wide case-insensitive unique names | Yes — `Lower(name)` unique constraint |
| D-P018-04 | No production category seeds | Yes — migration creates table only |
| D-P018-05 | Org-wide categories now; Centre Foundation before B2 | Yes — no Centre model; documented prerequisite |

Eight verification restatements all hold:

1. Existing `apps.finance`.
2. Director and Admin manage categories.
3. Manager and Accountant read-only.
4. Organization-wide case-insensitive unique names.
5. No production seeds.
6. Separate Centre Foundation before P018-B2.
7. Optional normalized unique category codes.
8. Activate/deactivate only; future Expense must snapshot category name.

Unresolved future decisions correctly remain open: D-P018-06…32 (except where noted as recommendations only).

---

## 4. Approved schema inventory

**Model:** `apps.finance.models.ExpenseCategory`
**Migration:** `apps/finance/migrations/0014_expense_category.py`
**Depends on:** `finance.0013_fee_followup_closure_reopen_lifecycle`

Exactly nine fields:

| Field | Definition |
| --- | --- |
| id | BigAutoField PK |
| name | CharField(max_length=120) |
| code | CharField(max_length=32, null=True, blank=True) |
| description | TextField(blank=True, default="") — **no** DB max_length |
| is_active | BooleanField(default=True) |
| created_by | FK User SET_NULL, related_name `expense_categories_created` |
| updated_by | FK User SET_NULL, related_name `expense_categories_updated` |
| created_at | DateTimeField(auto_now_add=True) |
| updated_at | DateTimeField(auto_now=True) |

No stored normalized-name field. No unapproved columns.

---

## 5. Database constraints and indexes

| Name | Expression / fields |
| --- | --- |
| `finance_expensecategory_name_ci_uniq` | `UniqueConstraint(Lower("name"))` |
| `finance_expensecategory_code_uniq` | Unique on `code` where `code IS NOT NULL` |
| `finance_expcat_active_name_idx` | Index (`is_active`, `name`) |

Verified on isolated SQLite (fresh + upgrade). Multiple NULL/absent codes permitted. DB-backed duplicate prevention tested independently of forms (`IntegrityError` paths in B1A tests).

**Unicode / collation limitation:** SQLite `Lower()` is ASCII-oriented for case folding; PostgreSQL `Lower()` follows DB collation. Full Unicode case-folding equivalence across engines is **not** claimed. Production PostgreSQL concurrency remains a release requirement.

---

## 6. Category validation

### Name

Required; empty/whitespace rejected; trim normalization; max 120; 121 rejected; readable capitalization preserved; CI duplicate rejected including inactive; self-retain on edit.

### Code

Pattern `^[A-Z0-9_-]{1,32}$` after trim → upper → validate → uniqueness.
Valid: RENT, ELEC, IT_EQUIPMENT, OFFICE-01, MKTG2027.
Normalized: rent→RENT, office-01→OFFICE-01.
Invalid: OFFICE RENT, RENT@01, IT/01, RENT.01, RENT#01.
Absent codes consistent as NULL; duplicates vs inactive rejected; 32 ok / 33 rejected.

### Description

Optional; app max **2000**; 2001 rejected by service and form; TextField has no DB max_length; HTML/script escaped in templates; punctuation/line breaks preserved as plain text.

---

## 7. Lifecycle

Create (active default) → edit → deactivate → reactivate. PK preserved. `created_by` / `created_at` unchanged on lifecycle. `updated_by` / `updated_at` update on meaningful changes. No-op deactivate/reactivate safe. Inactive remain visible/searchable and reserve uniqueness. No operational hard-delete route.

---

## 8. Permissions

| Role | View | Manage |
| --- | --- | --- |
| Director | Yes | Yes |
| Admin | Yes | Yes |
| Manager | Yes | No |
| Accountant (`FINANCE`) | Yes | No |
| Counsellor | No | No |
| Unauthenticated | Redirect login | — |
| Other roles | Deny by default | Deny |

UI visibility and direct POST/URL checks covered. Authorization is server-side (`role_required` + permission helpers).

---

## 9. Alternate entry-point security

| Path | Status |
| --- | --- |
| Views / URLs | Manage mutations require `can_manage_expense_categories` |
| Services | Authenticated actor required; no actor spoofing from POST body |
| Forms | Normalize via service rules |
| Django admin | Read-only; no add/delete; empty bulk actions |
| Hard delete route | Absent |
| Timestamps | Protected via service `update_fields` |
| ORM / raw SQL bypass | Still possible for privileged DB users — B19/P021 preserved |

---

## 10. Transaction and audit

Mutations use `@transaction.atomic` + `select_for_update` on updates/lifecycle. Integrity conflicts mapped to ValidationError (no raw DB disclosure).
`emit_expense_category_audit` is **log-only** — not immutable transactional history. No new audit table. Durable evidence = category row metadata.

---

## 11. Navigation / KPI / register

- Expenses sidebar visible only to authorized roles; routes to Category Master workspace (temporary B1 landing).
- Active nav state via `data-nav="expenses"`.
- No expense-transaction links; no duplicate Expenses entries.
- KPIs: Total / Active / Inactive; invariant Total = Active + Inactive; counts from full population (not page); KPI links apply filters; empty DB → zeros.
- Search name/code; status filters; clear; invalid page/filter handled; order deterministic; page size 20 default; filters preserved; inactive searchable when filter permits.

---

## 12. Original 105 acceptance scenarios

Evidence base: `apps/finance/tests/test_expense_categories.py` (22) + B1A extras (15) + browser pack + schema/admin/doc inspection (this checkpoint).

| Set | Result |
| --- | --- |
| MOD01–MOD20 | **PASS** (each) |
| LIF01–LIF15 | **PASS** (each) |
| PER01–PER20 | **PASS** (each) |
| REG01–REG20 | **PASS** (each) |
| SEC01–SEC15 | **PASS** (each; PG concurrency = documented plan only, not falsely claimed executed) |
| UI01–UI15 | **PASS** (each; browser + template inspection) |

**105 / 0 / 0**

---

## 13. Additional 25 acceptance scenarios (ACC01–ACC25)

| ID | Result | Evidence |
| --- | --- | --- |
| ACC01 | PASS | Parent `b230f9d`; P017-B4A 690 |
| ACC02 | PASS | ARC45 pack re-verified |
| ACC03 | PASS | D-P018-01…05 + C50/C51 |
| ACC04 | PASS | Nine-field schema test + model |
| ACC05 | PASS | Only `0014_expense_category` |
| ACC06 | PASS | No normalized-name field |
| ACC07 | PASS | Seed count 0 fresh/upgrade |
| ACC08 | PASS | Code normalize order tests |
| ACC09 | PASS | Valid code examples |
| ACC10 | PASS | Invalid code examples |
| ACC11 | PASS | Description 2000 accepted |
| ACC12 | PASS | Description 2001 rejected |
| ACC13 | PASS | Service ValidationError paths |
| ACC14 | PASS | DB name IntegrityError test |
| ACC15 | PASS | DB code IntegrityError test |
| ACC16 | PASS | Design reviewed (atomic + constraints); PG concurrent plan documented |
| ACC17 | PASS | Deactivate/reactivate PK tests |
| ACC18 | PASS | Admin add/delete/bulk blocked |
| ACC19 | PASS | GET deactivate does not mutate |
| ACC20 | PASS | No Centre/Location/Branch/Campus |
| ACC21 | PASS | No Expense transaction model |
| ACC22 | PASS | Spec requires PROTECT + snapshot |
| ACC23 | PASS | Receipt defaults in `base.py` |
| ACC24 | PASS | Browser 56 + ORM JSON |
| ACC25 | PASS | Staged scope review for commit |

**25 / 0 / 0**

**Consolidated named scenarios: 130 passed, 0 failed, 0 blocked.**

---

## 14. Integrated E2E A–F

| Workflow | Result |
| --- | --- |
| A Lifecycle | PASS — create rent→RENT, edit, deactivate, search inactive, reactivate, PK, KPI invariant |
| B Duplicates/boundaries | PASS — CI/whitespace/inactive name; code; lengths; failed submits create no partial rows |
| C Permissions | PASS — Dir/Admin manage; Mgr/Acct read-only; Counsellor/anon denied; unauthorized POST no DB change; admin protected |
| D Register/nav | PASS — >20 categories pagination; KPI/search/filters; desktop + mobile nav; read-only presentation |
| E Finance regression | PASS — full suite includes enquiry/admission/payment/reversal/fee-change/receipt/installments/follow-up/dues/dashboard |
| F Mobile | PASS — seven-width screenshots; overflow 0; category CRUD/search/validation usable |

---

## 15. Full regression

| Item | Actual |
| --- | --- |
| P017-B4A baseline | 690 passed |
| P018-B1 reported | 712 passed (22 category tests) |
| P018-B1A collected | **727** |
| Passed | **727** |
| Failed | **0** |
| Skipped | **0** |
| Errors | **0** |
| Category tests | 22 (`test_expense_categories.py`) |
| Additional B1A tests | 15 (`test_expense_categories_b1a.py`) |
| Calendar note | `test_fee_installments` past-due reason for post-2026-12-04 AS_OF (test-only) |

Commands: `pytest -q` under `config.settings.test` (SQLite `:memory:`, no Neon).

---

## 16. Django and migration checks

```text
python manage.py check --settings=config.settings.test  → OK (0 issues)
python manage.py makemigrations --check --dry-run --settings=config.settings.test  → No changes detected
```

---

## 17. Fresh and upgrade migration verification

Script: `docs/verification/p018-b1a/_migration_verify.py`
Results: `migration-results.json`

| Path | Result |
| --- | --- |
| A Fresh migrate | ExpenseCategory table; exact columns; constraints/indexes; **0** seeds |
| B Upgrade 0013→0014 | Pre-existing admission + payment preserved; table added; **0** seeds; no unrelated schema drift observed |

Rollback: reverse of `0014` would drop `finance_expensecategory` only; do **not** execute destructive rollback on shared DBs.

---

## 18. Category ORM performance

| N | Request queries |
| ---: | ---: |
| 0 | 4 |
| 10 | 5 |
| 100 | 5 |
| 500 | 5 |
| 1000 | 5 |

KPI aggregation bounded; pagination DB-side; `select_related("updated_by")`; no uncontrolled N+1. Evidence: `orm-category.json`.

---

## 19. Dashboard performance preservation

Compared to P017-B4A accepted 22 / 25 / 25 / 25 / 25:

| N admissions | Dashboard queries |
| ---: | ---: |
| 0 | 22 |
| 10 | 25 |
| 100 | 25 |
| 500 | 25 |
| 1000 | 25 |

No admission-dependent query growth reintroduced.

---

## 20. Browser verification

Re-run against final implementation (`_browser_verify.py`).

| Item | Actual |
| --- | --- |
| Combinations | **56 / 56** |
| Horizontal overflow | **0** |
| Console errors | **0** |
| Screenshots | `docs/verification/p018-b1/screenshots/` (8 screens × 7 widths) |
| Results JSON | `docs/verification/p018-b1/browser-results.json` (+ copy under p018-b1a) |

Screens: default, active, inactive, search, add, edit, deactivate confirm, empty.
Widths: 320, 375, 390, 768, 1024, 1440, 1920.

---

## 21. PostgreSQL verification boundary

Documented only (Neon **not** accessed):

- Uniqueness via declarative constraints (`Lower(name)`, partial unique code).
- Concurrent duplicate-name / duplicate-code / update-conflict plans require PostgreSQL isolation tests before production.
- Activation/deactivation uses row locks; still subject to DB-level races under extreme concurrency without PG proof.
- SQLite acceptance does **not** certify PostgreSQL concurrency.

---

## 22. Centre Foundation boundary

- No Centre / Location / Branch / Campus / UserCentre models.
- ExpenseCategory is organization-wide.
- Anantapuramu remains branding, not an authorization boundary.
- EX18 requires genuine centre association before expense transactions.
- Centre Foundation must be separately designed and approved before P018-B2.
- Existing admissions/payments/receipts must not be auto-reassigned to centres without separate approval.

---

## 23. Future Expense integration requirements (documented, not implemented)

- `Expense.category` → `ExpenseCategory` with **PROTECT**.
- `category_name_snapshot` required.
- Inactive categories ineligible for new expenses.
- Historical snapshots retained; rename does not rewrite history.

---

## 24. Production safety

| Gate | Status |
| --- | --- |
| RECEIPT_ISSUANCE_ENABLED default | False |
| RECEIPT_EXTERNAL_REGISTER_VERIFIED default | False |
| RECEIPT_VOID_INTEGRATION_READY default | True |
| RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED default | False |
| Operational fee schedule activation | BLOCKED |
| Live MOT issuance | BLOCKED |
| Neon / `.env` | Untouched |
| Production seeds / EXP / MOT allocation | None |
| Deploy config changes | None |

---

## 25. Remaining limitations

- No Expense transactions / payments / approvals / recurring.
- No Centre Foundation.
- Log-only category audit (B19/P021).
- PostgreSQL concurrency not executed.
- Live MOT / operational activation still blocked.
- P018 as a whole is **not** complete.

---

## 26. Final acceptance conclusion

All mandatory P018-B1A gates passed.

**P018-B1A: ACCEPTED**
**P018-B1: COMPLETE (accepted)**
**P018 overall: NOT COMPLETE** (B2+ remain)

**STOP** after local Git checkpoint. Do not push, merge, deploy, implement Centre Foundation, or start P018-B2 without explicit authorization.
