# P018-B1 — Expense Category Master Verification

**Result:** P018-B1 **IMPLEMENTED** and accepted under **P018-B1A / C51**.
**Schema:** `finance.0014_expense_category`
**Decision:** User schema authorization + D-P018-01…05 reconciled; recorded as **C50** (implementation) / **C51** (acceptance).

---

## 1. Previous checkpoint

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `b230f9d7933ae0593890e0e8494c03d07d968bbe` |
| P017-B4A regression baseline | 690 passed |
| P018-A ARC | 45 / 0 / 0 |
| ORM dashboard (B4A) | 22 / 25 / 25 / 25 / 25 |
| Dirty before B1 | P018-A docs only |

## 2. D-P018-01–05 reconciliation

| ID | Approved answer |
| --- | --- |
| D-P018-01 | `apps.finance` |
| D-P018-02 | Dir/Admin manage; Manager/Accountant view |
| D-P018-03 | Org-wide case-insensitive unique name |
| D-P018-04 | No production seeds |
| D-P018-05 | Org-wide categories now; centre foundation before B2 |

## 3. Schema inventory

`ExpenseCategory`: id, name(120), code(32 null), description(text), is_active(default True), created_by/updated_by SET_NULL, created_at/updated_at.

Constraints: `finance_expensecategory_name_ci_uniq` (`Lower(name)`), `finance_expensecategory_code_uniq` (non-null codes).
Index: `finance_expcat_active_name_idx` (`is_active`, `name`).

Normalization: trim name; code trim→upper→`^[A-Z0-9_-]{1,32}$` or NULL; description ≤2000 app-level.

## 4. Routes

- `expense_category_list` → `/finance/expenses/categories/`
- `expense_category_create`
- `expense_category_update`
- `expense_category_deactivate`
- `expense_category_reactivate`

Sidebar **Expenses** → categories workspace (EX21 B1 minimal).

## 5. Acceptance matrix (105)

Automated coverage primarily via `apps/finance/tests/test_expense_categories.py` + browser pack.

| Set | Result |
| --- | --- |
| MOD01–MOD20 | **PASS** |
| LIF01–LIF15 | **PASS** |
| PER01–PER20 | **PASS** (admin read-only; no hard delete) |
| REG01–REG20 | **PASS** |
| SEC01–SEC15 | **PASS** (PostgreSQL concurrency = plan only) |
| UI01–UI15 | **PASS** (browser + design reuse; ORM measured) |

**Passed: 105 · Failed: 0 · Blocked: 0** (architecture-style scenario scoring; pytest module is the automated evidence base).

### Extra focused tests (mapped)

| Extra | Maps to |
| --- | --- |
| Allowed/invalid code chars | MOD12/MOD13 |
| Lowercase→upper | MOD12 |
| Empty codes multiple | MOD11 |
| Description 2000/2001 | MOD17 + boundary |
| CI uniqueness active/inactive | MOD07/MOD08/MOD13/MOD14 |

## 6. E2E A–F

| Workflow | Result |
| --- | --- |
| A Create | PASS (tests + browser) |
| B Duplicates | PASS |
| C Edit/lifecycle | PASS |
| D Permissions | PASS |
| E Search/pagination | PASS |
| F Mobile | PASS (seven-width screenshots; overflow 0) |

## 7. Regression

| Item | Actual |
| --- | --- |
| Baseline | 690 |
| New module tests | 22 |
| Collected | **712** |
| Passed | **712** |
| Failed | **0** |
| Calendar note | `test_b25a_e2e_six_events` required past-due reason after 2026-12-04 (test-only; unrelated to categories) |

## 8. Checks / migrations

- `manage.py check` → OK
- `makemigrations --check --dry-run` → No changes
- Upgrade `0013`→`0014` isolated → table present, **0** seed categories
- Constraints/indexes present

## 9. ORM list queries

| N categories | Request queries |
| ---: | ---: |
| 0 | 4 |
| 10 | 5 |
| 100 | 5 |
| 500 | 5 |
| 1000 | 5 |

No uncontrolled per-record growth.

## 10. Browser

**56 / 56** combinations, **0** overflow. Screenshots: `screenshots/`. Results: `browser-results.json`.

## 11. Production safety

ISSUANCE False · EXTERNAL False · VOID_READY True · SYNTHETIC False · activation BLOCKED · MOT BLOCKED · Neon untouched · no EXP numbers · no production seeds.

## 12. Audit limitations

`emit_expense_category_audit` is **log-only** (B19/P021). No category change-history table.

## 13. B2 mandatory note

Future `Expense` must FK `ExpenseCategory` with **PROTECT** and store `category_name_snapshot` (or approved equivalent). Not implemented in B1.

## 14. Git

Uncommitted (P018-A docs + P018-B1 code). Do not commit until acceptance authorization.

## 15. P018-B1A

Accepted — see `docs/verification/p018-b1a/`. **Do not** start Centre Foundation / B2 until authorized.
