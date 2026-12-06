# Faculty Compensation Data Model Proposal (P019-A)

**Status:** P019-B1 **implemented** agreement configuration (`finance.0019`). Entitlement/payout models remain proposed only.
**Parent:** `docs/FACULTY_COMPENSATION_SPECIFICATION.md` (C68 / FC01–FC22; B1 = C69)

---

## 1. Placement

| Option | Verdict |
| --- | --- |
| `apps.finance` compensation models | **Recommended** — matches ARCHITECTURE_BASELINE / P13 (expenses, payments, receipts, faculty payouts in finance; reports read them) |
| New `apps.compensation` | Rejected for R1 — extra app without approved need |
| Fields on `faculty.Faculty` | Rejected — agreements/payouts are financial transactions |
| Reuse `Expense` / `ExpensePayment` | **Rejected** — EX20 / FC01 |

Proposed package layout (future B1+):

```text
apps/finance/
  faculty_compensation_agreements.py   # services
  faculty_compensation_entitlements.py
  faculty_compensation_payouts.py
  faculty_compensation_reports.py      # read-only later
```

Models live in `apps/finance/models.py` (or a split module imported from it), migrations continue the `finance` graph after `0018`.

---

## 2. Proposed model inventory

None of the following exist today.

### 2.1 FacultyCompensationAgreement

Purpose: durable scheme configuration for a faculty member.

| Field (proposed) | Notes |
| --- | --- |
| `agreement_number` | Optional early number or allocate on activate — **D-P019-03** |
| `faculty` | FK `faculty.Faculty` `PROTECT` |
| `centre` | FK `core.Centre` `PROTECT` + name/code snapshots |
| `scheme` | `FIXED` \| `PERCENT_COLLECTIONS` |
| `fixed_amount` | Decimal nullable; required when FIXED |
| `percent_rate` | Decimal nullable; required when PERCENT; e.g. max_digits=5 decimal_places=2 |
| `batch` | optional FK `batches.Batch` `PROTECT` |
| `course` | optional FK `courses.Course` `PROTECT` |
| `effective_from` / `effective_to` | date range |
| `status` | DRAFT / ACTIVE / SUPERSEDED / CANCELLED |
| `notes` | text |
| audit | `created_by` / `updated_by` / timestamps |

Constraints: scheme-consistent amount/rate check; no overlapping ACTIVE agreements for same faculty+batch scope (**D-P019-04**). Soft lifecycle only — no hard delete.

### 2.2 FacultyCompensationSequence / FacultyCompensationPayoutSequence

Purpose: atomic `FCE-YYYY-####` and `FCPAY-YYYY-####` allocation (year in Asia/Kolkata). Pattern matches ExpenseSequence / ExpensePaymentSequence — not count-plus-one.

### 2.3 FacultyCompensationEntitlement

Purpose: approved obligation for a period/batch.

| Field (proposed) | Notes |
| --- | --- |
| `entitlement_number` | `FCE-YYYY-####` immutable after submit |
| `agreement` | FK `PROTECT` |
| `faculty` | denormalized FK snapshot |
| `centre` | FK + snapshots |
| `batch` | optional FK + batch_number snapshot |
| `period_start` / `period_end` | inclusive business dates |
| `scheme_snapshot` | FIXED / PERCENT |
| `base_collections_amount` | Decimal; 0 for FIXED |
| `calculated_amount` | Decimal obligation |
| `approval_status` | DRAFT / PENDING_APPROVAL / APPROVED / REJECTED / CANCELLED |
| `submission_version` | positive int |
| `base_payment_frontier` | optional watermark of max payment id considered |
| actors | created_by, submitted_by, decided_by + timestamps/reasons |
| idempotency_key | nullable unique |

Derived outstanding = calculated_amount − sum(valid POSTED payouts). Do **not** use SUM DISTINCT on amounts as a general join fix.

### 2.4 FacultyCompensationApprovalHistory

Append-only decision history (mirror ExpenseApprovalHistory). Immutable terminal rows.

### 2.5 FacultyCompensationPayout

Purpose: actual cash/bank movement to faculty.

| Field (proposed) | Notes |
| --- | --- |
| `payout_number` | `FCPAY-YYYY-####` |
| `entitlement` | FK `PROTECT` |
| `amount` | positive Decimal |
| `payment_date` | actual payout date |
| `mode` | Cash/UPI/Bank/Card |
| `transaction_reference` | required for non-cash |
| `status` | POSTED / REVERSED |
| reversal metadata | Director-only; consistent constraint like student Payment / ExpensePayment |
| `idempotency_key` | unique nullable |
| `centre` | FK + snapshots |
| proof attachment | optional private FileField association (**D-P019-08**) |

### 2.6 FacultyCompensationPayoutAllocation (optional)

Only if one payout may cover multiple entitlements. **Default recommendation:** one payout → one entitlement (simpler; FC07). Multi-allocation deferred (**D-P019-05**).

### 2.7 Not proposed in R1 P019-A

- Faculty bank detail master
- Automatic monthly generator / Celery
- Link table from Expense to Faculty
- Historical as-of reconstruction beyond current outstanding

---

## 3. Relationships

```mermaid
erDiagram
  Faculty ||--o{ FacultyCompensationAgreement : has
  Centre ||--o{ FacultyCompensationAgreement : scopes
  Batch ||--o{ FacultyCompensationAgreement : optional
  FacultyCompensationAgreement ||--o{ FacultyCompensationEntitlement : generates
  FacultyCompensationEntitlement ||--o{ FacultyCompensationApprovalHistory : audits
  FacultyCompensationEntitlement ||--o{ FacultyCompensationPayout : settles
  Payment }o--|| Batch : batch_at_payment
```

Student `Payment` is **read-only input** to percentage bases. No FK from Payment to entitlement is required for R1; base is computed and snapshotted onto the entitlement at submit/approve time.

---

## 4. Deletion policy

| Model | Policy |
| --- | --- |
| Agreement | Soft status only |
| Entitlement | Soft status; PROTECT from payouts |
| Payout | No delete; reverse only |
| History | Append-only |
| Faculty / Batch / Centre | PROTECT while referenced |

---

## 5. Migration dependency (future)

- Depends on: `faculty.0001_initial`, `batches.0001_initial`, `core` Centre migrations, current `finance.0018`
- First compensation migration expected as additive `finance.0019_…` only when B1 authorized
- **P019-A introduces no migration**

---

## 6. Consistency with accepted finance patterns

| Pattern | Reuse |
| --- | --- |
| Sequence row + `select_for_update` | EXP / EXPPAY / REC / PAY / FUP |
| Director full reverse | Payment / ExpensePayment |
| Self-approval block | Expense approval |
| Centre scope helpers | CF + expense views |
| Idempotency keys | Payment / ExpensePayment |
| Application freeze on save | Payment / ExpensePayment fields |

---

## 7. Explicit non-models

Do not add `ExpenseCategory` named “Faculty Salary” for compensation posting. Staff salary (non-faculty employees) remains ordinary Expense Management if/when needed — out of P019 faculty domain.
