# P018-A — Expense Management Architecture Verification

**Task:** OjasIMS-R1-P018-A
**Result:** Architecture documentation **COMPLETE**. Operational expense functionality **NOT implemented**.
**Decision:** **C49** (EX01–EX22).

---

## 1. P017-B4A checkpoint evidence

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `b230f9d7933ae0593890e0e8494c03d07d968bbe` |
| P017-B4A commit | `b230f9d7933ae0593890e0e8494c03d07d968bbe` |
| Message | `feat(dashboard): complete fee dues integration and finalize P017 acceptance` |
| Working tree at gate | Clean before P018-A docs |
| Ahead/behind `origin/feature_1` | `0 0` |
| Evidence pack | `docs/verification/p017-b4a/` |

### Final accepted P017 regression

**690 passed** (B4A).

### Original 118 acceptance / OPT25 / E2E / browser

Per `p017-b4a/README.md`: 118 matrix PASS; OPT01–OPT25 PASS; integrated E2E PASS; browser 56 / 0 overflow.

### Final P017 ORM measurements (post-optimization)

| N | Dashboard queries |
| --- | --- |
| 0 | 22 |
| 10 | 25 |
| 100 | 25 |
| 500 | 25 |
| 1000 | 25 |

Pre-fix: 22 / 73 / 523 / 2523. Uncontrolled per-admission growth gate **PASS**.

---

## 2. Repository assessment (summary)

- Apps: accounts, core, courses, faculty, batches, enquiries, admissions, finance, certificates, reports, audit — **no expenses app**.
- Roles include FINANCE (= Accountant in EX wording).
- No Centre/Location model; Anantapuramu is branding.
- Finance owns Payment/Receipt/schedules/follow-ups through migration `0013`.
- Prefer FUP/MOT sequence locking over Max() for EXP.
- No FileField / attachment models; MEDIA local/ephemeral on Render.
- Audit app empty; domain rows are durable evidence.
- Recommend Expense Management inside `apps.finance` (Option A) — **not registered/created**.

---

## 3. EX01–EX22 traceability

All twenty-two decisions recorded under **C49** in `docs/DECISION_LOG.md` and restated verbatim in `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md` §3.

---

## 4. Proposed architecture summary

| Topic | Proposal |
| --- | --- |
| Placement | `apps.finance` Option A (open D-P018-01) |
| Categories | Dynamic soft-delete master |
| Numbering | `EXP-YYYY-####` via sequence row |
| Centre | Gap → minimal Centre master (D-P018-05) |
| Approval | Separate from payment classification; no self-approve |
| Payments | Distinct `ExpensePayment`; modes EX09; partial EX10; Director reverse EX16 |
| Already-paid | EX07 org path in R1; reimbursement open |
| Recurring | Manual defs + occurrence uniqueness |
| Sidebar | Dedicated Expenses (EX21) |
| Exports | Deferred (EX22) |
| P019 | No faculty double-count |

---

## 5. Proposed model inventory

ExpenseCategory, ExpenseSequence, Expense, ExpenseApprovalHistory, ExpensePayment, ExpenseAttachment, RecurringExpense, RecurringExpenseOccurrence (candidate), Centre (gap/prerequisite), optional reimbursement/change entities. Details: `docs/EXPENSE_DATA_MODEL_PROPOSAL.md`.

**None implemented.**

---

## 6. Open business decisions

D-P018-01 … D-P018-32 in `docs/EXPENSE_IMPLEMENTATION_PLAN.md` §4.

---

## 7. Documentation inventory

| Document | Action |
| --- | --- |
| `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md` | Created |
| `docs/EXPENSE_DATA_MODEL_PROPOSAL.md` | Created |
| `docs/EXPENSE_SECURITY_PERMISSION_MATRIX.md` | Created |
| `docs/EXPENSE_IMPLEMENTATION_PLAN.md` | Created |
| `docs/verification/p018-a/README.md` | Created |
| `docs/DECISION_LOG.md` | C49 + proposed P018-* |
| `docs/DEVELOPMENT_STATUS.md` | Updated |
| `docs/DEVELOPMENT_ROADMAP.md` | Updated |
| `docs/FEATURE_GAP_ANALYSIS.md` | Updated |
| `docs/PROJECT_CONTEXT.md` | Updated |
| `docs/DATABASE_MODEL_REVIEW.md` | Updated |
| `docs/FINANCE_PAYMENT_SPECIFICATION.md` | Updated |
| `docs/DASHBOARD_SPECIFICATION.md` | Updated |
| `docs/SECURITY_REVIEW.md` | Updated |
| `docs/TESTING_STRATEGY.md` | Updated |

---

## 8. Architecture acceptance matrix (ARC01–ARC45)

| ID | Check | Result |
| --- | --- | --- |
| ARC01 | P017-B4A checkpoint verified | **PASS** |
| ARC02 | Final P017 ORM acceptance verified | **PASS** |
| ARC03 | Repository architecture inspected | **PASS** |
| ARC04 | EX01–EX22 recorded accurately | **PASS** |
| ARC05 | Application placement evaluated | **PASS** |
| ARC06 | Category architecture documented | **PASS** |
| ARC07 | Expense numbering documented | **PASS** |
| ARC08 | Centre architecture assessed | **PASS** (gap documented) |
| ARC09 | Expense model proposal complete | **PASS** |
| ARC10 | Approval lifecycle documented | **PASS** |
| ARC11 | Self-approval prevention documented | **PASS** |
| ARC12 | Approval history documented | **PASS** |
| ARC13 | Approval vs payment dimensions separated | **PASS** |
| ARC14 | Already-paid scenarios distinguished | **PASS** |
| ARC15 | Employee reimbursement distinction documented | **PASS** |
| ARC16 | Supporting proof rules documented | **PASS** |
| ARC17 | Attachment security documented | **PASS** |
| ARC18 | Vendor information architecture documented | **PASS** |
| ARC19 | GST information boundaries documented | **PASS** |
| ARC20 | Expense payment architecture documented | **PASS** |
| ARC21 | Partial payment rules documented | **PASS** |
| ARC22 | Reversal rules documented | **PASS** |
| ARC23 | Approved amendment options documented | **PASS** |
| ARC24 | Recurring expense architecture documented | **PASS** |
| ARC25 | Date and backdating rules documented | **PASS** |
| ARC26 | Permission matrix documented | **PASS** |
| ARC27 | Centre-level scope documented | **PASS** |
| ARC28 | Transaction locking strategy documented | **PASS** |
| ARC29 | Concurrency and idempotency documented | **PASS** |
| ARC30 | Durable audit evidence documented | **PASS** |
| ARC31 | Proposed ER diagram complete | **PASS** |
| ARC32 | Proposed lifecycle diagrams complete | **PASS** |
| ARC33 | Expense workspace specification complete | **PASS** |
| ARC34 | Reporting definitions documented | **PASS** |
| ARC35 | P019 double-counting prevention documented | **PASS** |
| ARC36 | P020 integration contract documented | **PASS** |
| ARC37 | Responsive design requirements documented | **PASS** |
| ARC38 | ORM performance requirements documented | **PASS** |
| ARC39 | Future testing strategy documented | **PASS** |
| ARC40 | Implementation roadmap documented | **PASS** |
| ARC41 | Open decision register complete | **PASS** |
| ARC42 | Production safety preserved | **PASS** (see §10) |
| ARC43 | No operational implementation introduced | **PASS** |
| ARC44 | No new database schema or migrations | **PASS** |
| ARC45 | Documentation consistency verified | **PASS** |

| Metric | Count |
| --- | --- |
| Passed | **45** |
| Failed | **0** |
| Blocked | **0** |

These are architecture documentation checks, not pytest counts.

---

## 9. Regression and schema verification

Commands (isolated `config.settings.test` via `.venv`; no Neon):

```text
.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.settings.test
.venv\Scripts\pytest.exe -q
```

| Check | Actual |
| --- | --- |
| Django check | **OK** (0 issues) |
| makemigrations --check --dry-run | **No changes detected** |
| Full pytest | **690 collected / 690 passed** (exit 0) |
| App/schema drift | **None** — only `docs/` paths dirty |

---

## 10. Production safety

| Gate | Status |
| --- | --- |
| RECEIPT_ISSUANCE_ENABLED default | **False** |
| RECEIPT_EXTERNAL_REGISTER_VERIFIED default | **False** |
| RECEIPT_VOID_INTEGRATION_READY default | **True** |
| RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED default | **False** |
| Operational fee schedule activation | **BLOCKED** |
| Live MOT issuance | **BLOCKED** |
| Neon / production DB | **Not accessed** |
| Expense functionality enabled | **No** |
| EXP numbers allocated | **No** |

---

## 11. Git status (P018-A)

Documentation changes left **uncommitted** per task restrictions.

Expected `git status --short`: docs only under `docs/`.

---

## 12. P018-B1 readiness

**Not ready to implement** until:

1. Explicit architecture acceptance.
2. Decisions D-P018-01, D-P018-05 (and category D-P018-02…04).
3. Explicit user authorization for P018-B1.

**STOP** after P018-A.
