# P018-CF-A — Centre Foundation Architecture Verification

**Task:** OjasIMS-R1-P018-CF-A
**Result:** Architecture documentation **COMPLETE**. Centre functionality **NOT implemented**.
**Status:** Awaiting architecture acceptance and D-CF decision approval.

---

## 1. P018-B1A checkpoint evidence

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `f2862bcb9a4c534dbd104ef731db3b1edf9161c6` |
| Message | `feat(finance): implement and verify expense category master` |
| Working tree at CF-A start | Clean |
| Ahead/behind `origin/feature_1` | ahead **1** / behind **0** |
| Latest finance migration | `0014_expense_category` |
| P018-A ARC | 45 / 0 / 0 |
| P018-B1A scenarios | 130 / 0 / 0 |
| B1A E2E A–F | PASS |
| B1A regression | **727 passed** |
| Fresh/upgrade migration | Verified under p018-b1a |
| Category ORM | 4 / 5 / 5 / 5 / 5 |
| Dashboard ORM | 22 / 25 / 25 / 25 / 25 |
| Browser | 56 / 0 overflow |
| Production safety | Preserved |

P018-B1A is **ACCEPTED** (C51). CF-A proceeds.

---

## 2. Existing infrastructure summary

- No Centre/Location/Branch/Campus/Organization models.
- `centre_label` / Anantapuramu is branding only.
- `Receipt.centre_name_snapshot` is branding text, not a Centre FK.
- Roles on `accounts.User`; permissions in `common.permissions`; no centre scope helpers.
- `apps.core` has no models yet; `common/` is helpers-only.
- Recommended placement: **`apps.core`** (D-CF-01 recommendation).

---

## 3. Documentation inventory

| Document | Action |
| --- | --- |
| `docs/CENTRE_FOUNDATION_SPECIFICATION.md` | Created |
| `docs/CENTRE_DATA_MODEL_PROPOSAL.md` | Created |
| `docs/CENTRE_AUTHORIZATION_PERMISSION_MATRIX.md` | Created |
| `docs/CENTRE_FOUNDATION_IMPLEMENTATION_PLAN.md` | Created (D-CF-01…32) |
| `docs/verification/p018-cf-a/README.md` | Created |
| Expense specs / roadmap / status / decision log | Updated (architecture proposed) |

---

## 4. Architecture acceptance matrix (ARC01–ARC50)

Documentation-level checks only — **not** operational implementation tests.

### ARC01–ARC10 — Existing architecture and dependencies

| ID | Check | Result |
| --- | --- | --- |
| ARC01 | P018-B1A checkpoint verified (commit, regression, evidence) | **PASS** |
| ARC02 | P018-A ARC45 pack referenced and preserved | **PASS** |
| ARC03 | Latest migration `finance.0014` verified | **PASS** |
| ARC04 | Repository apps/models inspected for org/centre concepts | **PASS** |
| ARC05 | User model and roles inspected | **PASS** |
| ARC06 | `common.permissions` pattern inspected | **PASS** |
| ARC07 | Middleware/session/context processors assessed | **PASS** |
| ARC08 | Navigation/sidebar gating assessed | **PASS** |
| ARC09 | Audit conventions and B19/P021 limitations recorded | **PASS** |
| ARC10 | Branding Anantapuramu ≠ authorization documented | **PASS** |

### ARC11–ARC20 — Data model and lifecycle

| ID | Check | Result |
| --- | --- | --- |
| ARC11 | Application placement options evaluated | **PASS** |
| ARC12 | Centre field inventory proposed with types/nullability | **PASS** |
| ARC13 | Unnecessary enterprise fields rejected/deferred | **PASS** |
| ARC14 | No multi-tenant Organization model required for R1 | **PASS** |
| ARC15 | Code/name uniqueness and normalization proposed | **PASS** |
| ARC16 | Code mutability options recorded (D-CF-04) | **PASS** |
| ARC17 | Soft-deactivate lifecycle proposed; hard delete forbidden | **PASS** |
| ARC18 | Deactivation impact on expenses/memberships left explicit where open | **PASS** |
| ARC19 | Constraints/indexes proposed | **PASS** |
| ARC20 | No models/migrations generated in CF-A | **PASS** |

### ARC21–ARC30 — Membership and authorization

| ID | Check | Result |
| --- | --- | --- |
| ARC21 | UserCentreMembership candidate proposed | **PASS** |
| ARC22 | Multi-centre membership cardinality assessed | **PASS** |
| ARC23 | Unique user-centre pair proposed | **PASS** |
| ARC24 | Soft revocation vs hard delete assessed | **PASS** |
| ARC25 | History table optional and open (D-CF-20) | **PASS** |
| ARC26 | Role × centre intersection model documented | **PASS** |
| ARC27 | Director/Admin/Manager/Accountant/Counsellor policies proposed | **PASS** |
| ARC28 | Admin not auto-granted via is_staff alone | **PASS** |
| ARC29 | Scope helper names proposed (fail-closed) | **PASS** |
| ARC30 | Complete centre-management permission matrix drafted | **PASS** |

### ARC31–ARC40 — Security, history, financial integration

| ID | Check | Result |
| --- | --- | --- |
| ARC31 | Cross-centre leakage / IDOR threats assessed | **PASS** |
| ARC32 | Stale session / forged centre id mitigations proposed | **PASS** |
| ARC33 | Membership assignment escalation controls proposed | **PASS** |
| ARC34 | Django admin / ORM-SQL bypass honesty preserved | **PASS** |
| ARC35 | Historical snapshots vs current authz distinguished | **PASS** |
| ARC36 | Future Expense PROTECT + snapshots proposed | **PASS** |
| ARC37 | ExpenseCategory remains org-wide (no centre FK) | **PASS** |
| ARC38 | No automatic backfill of admissions/payments/receipts | **PASS** |
| ARC39 | Users without membership compatibility rule documented | **PASS** |
| ARC40 | Audit durable vs log-only distinction documented | **PASS** |

### ARC41–ARC50 — Migration, roadmap, production safety

| ID | Check | Result |
| --- | --- | --- |
| ARC41 | Migration sequence sketch without reserving wrong numbers | **PASS** |
| ARC42 | Fresh/upgrade/rollback implications documented | **PASS** |
| ARC43 | Initial centre bootstrap / deadlock avoidance proposed | **PASS** |
| ARC44 | No seed records created in CF-A | **PASS** |
| ARC45 | PostgreSQL concurrency plan documented (not executed) | **PASS** |
| ARC46 | Implementation roadmap CF-B1/B2/B3/BA + B2 dependency | **PASS** |
| ARC47 | D-CF-01…32 register complete with options/recommendations | **PASS** |
| ARC48 | Recommendations not marked approved | **PASS** |
| ARC49 | Regression unchanged vs B1A; Django check + makemigrations clean | **PASS** |
| ARC50 | Production safety gates preserved; Neon untouched | **PASS** |

| Metric | Count |
| --- | --- |
| Passed | **50** |
| Failed | **0** |
| Blocked | **0** |

---

## 5. Regression and schema verification (CF-A)

Commands (isolated `config.settings.test`; no Neon):

```text
.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.venv\Scripts\pytest.exe -q
```

| Check | Actual |
| --- | --- |
| Previous B1A accepted | **727 passed** |
| Current collected | **727** |
| Passed | **727** |
| Failed | **0** |
| Skipped | **0** |
| Errors | **0** |
| Django check | **OK** |
| makemigrations --check | **No changes detected** |
| Code/schema drift from CF-A | **None** — documentation only |

---

## 6. Production safety

| Gate | Status |
| --- | --- |
| RECEIPT_ISSUANCE_ENABLED | False |
| RECEIPT_EXTERNAL_REGISTER_VERIFIED | False |
| RECEIPT_VOID_INTEGRATION_READY | True |
| RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED | False |
| Operational fee schedule activation | BLOCKED |
| Live MOT issuance | BLOCKED |
| Neon / `.env` | Untouched |
| Centre / membership records | **Not created** |
| Expense / EXP allocation | None |
| Deploy | Not performed |

---

## 7. Git status (P018-CF-A)

Documentation changes left **uncommitted** per task restrictions.

Expected dirty paths: `docs/CENTRE_*.md`, `docs/verification/p018-cf-a/`, and related doc updates only.

---

## 8. P018-CF-B1 readiness

**Not ready to implement** until:

1. Explicit architecture acceptance of CF-A docs.
2. Approval of mandatory D-CF decisions for B1 (at least D-CF-01, 02, 03, 05, 07, 08, 25, 30).
3. Explicit schema/UI authorization message for P018-CF-B1.

**STOP** after P018-CF-A. Do not implement Centre Master, membership, scope helpers, or P018-B2.
