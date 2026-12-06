# Expense Data Model Proposal (P018-A)

**Status:** `ExpenseCategory` (`finance.0014`, C50–C51). **`ExpenseSequence`, `Expense`, `ExpenseAttachment`** (`finance.0015`, C55–C56). **`ExpenseApprovalHistory` + approval denorm fields** (`finance.0016`, C57–C58). **`ExpensePaymentSequence`, `ExpensePayment`**; optional `ExpenseAttachment.expense_payment` FK (`finance.0017`, C59–C60). **`RecurringExpenseSequence`, `RecurringExpense`, `RecurringExpenseOccurrence`, `RecurringExpenseChangeHistory`** (`finance.0018`, C61–C62); occurrence OneToOne → `Expense`. `core.Centre` + membership (C54). **P018-B6 (C63–C64):** reporting is read-only — **no new models/migrations**. **Still proposed only:** amendment entities (D-P018-13 deferred).
**Parent:** `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md`
**Approved business IDs:** EX01–EX22 / C49; D-P018-01…05 / C50

Entities below are labeled **Implemented**, **Proposed**, **Candidate (unapproved)**, or **Reuse existing**.

---

## 1. Placement

**Home (resolved C50 / D-P018-01):** `apps.finance`. Dedicated `apps.expenses` was not selected for B1.

Do not reuse `finance.Payment`, `Receipt`, or MOT/`PAY` sequences for expense outflows.

---

## 2. Model inventory

### 2.1 ExpenseCategory — **Implemented (P018-B1 / C50)**

| Aspect | Proposal |
| --- | --- |
| Purpose | Dynamic operational category master |
| Fields | `name` Char(120); optional `code` Char(32); `description` Text blank; `is_active` Bool default True; `created_by`/`updated_by` FK User SET_NULL; timestamps |
| Nullability | name required; code optional |
| Relationships | 1:N Expense |
| Deletion | Soft deactivate only; PROTECT from Expense |
| Uniques | Org-wide CI unique name (**Resolved D-P018-03 / C50**); optional unique code when set |
| Indexes | `(is_active, name)` |
| Immutability | Name may change; expenses should retain `category_name_snapshot` |
| History | Inactive remain reportable |

### 2.2 Centre — Candidate prerequisite (EX18 / D-P018-05 / P018-CF-A)

Detailed proposal moved to `docs/CENTRE_DATA_MODEL_PROPOSAL.md` (C52). Summary:

| Aspect | Proposal |
| --- | --- |
| Purpose | Durable location for expense association and scope |
| Fields | `code`, `name`, `is_active`, timestamps, audit actors |
| Status | **Implemented (P018-CF / C54)** — see `CENTRE_DATA_MODEL_PROPOSAL.md` |
| Note | B2 consumes centre PROTECT + snapshots per C55 |

### 2.3 ExpenseSequence — **Implemented (P018-B2 / `finance.0015`, EX02 / C55)**

| Aspect | Proposal |
| --- | --- |
| Purpose | Annual concurrency-safe EXP allocator |
| Fields | `year` PositiveInt; `next_number` PositiveInt; optional `key` |
| Pattern | Mirror `FeeFollowUpSequence` + `select_for_update` |
| Uniques | Unique year (org-wide) |
| Anti-pattern | Do not use count()/max() alone |

### 2.4 Expense — **Implemented (P018-B2 `finance.0015` + B3 `finance.0016` + B4 derived pay state)**

| Field | Type | Null | Notes |
| --- | --- | --- | --- |
| expense_number | Char(32) | no | `EXP-YYYY-####` unique immutable |
| category | FK Category PROTECT | no | |
| category_name_snapshot | Char(120) | no | Historical display |
| centre | FK Centre PROTECT | no* | *requires Centre; open interim |
| title | Char(200) | no | |
| description | Text | blank | |
| expense_date | Date | no | Asia/Kolkata business |
| vendor_name | Char(200) | no | EX12 |
| vendor_contact | Char(200) | blank | |
| vendor_phone | Char(20) | blank | Minimize PII |
| vendor_email | Email | blank | |
| amount | Decimal(12,2) | no | > 0 |
| due_date | Date | null | Recurring/manual |
| supplier_gstin | Char(15) | blank | EX19 |
| invoice_number | Char(64) | blank | |
| invoice_date | Date | null | |
| taxable_amount | Decimal(12,2) | null | Optional tax block |
| cgst_amount / sgst_amount / igst_amount | Decimal(12,2) | null | |
| other_charges | Decimal(12,2) | null | |
| invoice_total | Decimal(12,2) | null | Must reconcile when tax present |
| documents_available | Bool | no | |
| missing_document_reason | Text | blank | Required if no docs (EX11) |
| backdated_reason | Text | blank | Required if backdated (EX15) |
| approval_status | Char | no | DRAFT/PENDING_APPROVAL/APPROVED/REJECTED/(CANCELLED) |
| funding_classification | Char | no | ORG_OBLIGATION / ORG_ALREADY_PAID / EMPLOYEE_FUNDED / … (**open**) |
| incurred_by | FK User | null | Optional conflict identity |
| created_by / updated_by | FK User | null | |
| submitted_at / submitted_by | | null | |
| approved_at / approved_by | | null | **B3 denorm** (+ history) |
| rejected_at / rejected_by / rejection_reason | | | **B3** |
| cancelled_at / cancelled_by / cancellation_reason | | | **B3** (unpaid approved cancel) |
| submission_version | PositiveInt | no | **B3** — incremented on submit/resubmit |
| recurring_occurrence | FK | null | Optional link |
| created_at / updated_at | DateTime | | |

**Constraints:** unique expense_number; amount ≥ 0.01; check documents XOR missing reason; check backdate reason when expense_date < created local date; tax arithmetic check when any tax field set.

**Indexes:** expense_date, approval_status, centre, category, vendor_name, (approval_status, expense_date).

**Immutability:** number forever; financial fields locked per lifecycle rules.

**Service invariants:** EX05 approval required before ordinary org payments; EX06 no self-approve; payments cannot exceed approved payable for org obligations.

### 2.5 ExpenseApprovalHistory — **Implemented (P018-B3 / `finance.0016`, C57–C58)**

Append-only: expense FK PROTECT; `event_type` (SUBMIT/WITHDRAW/APPROVE/REJECT/REOPEN/CANCEL); from_status; to_status; `submission_version`; actor; acted_at; reason; amount_snapshot; centre_id_snapshot; unique idempotency_key; metadata JSON.

No silent overwrite; pairs with denorm fields on `Expense`.

### 2.6 ExpensePayment — **Implemented (P018-B4 / `finance.0017`, C59–C60)**

| Field | Notes |
| --- | --- |
| payment_number or public_id | **`EXPPAY-YYYY-####`** (D-P018-07 / C59) |
| expense | FK PROTECT |
| amount | Decimal(12,2) > 0 |
| payment_date | Date (≠ expense_date) |
| mode | Cash/UPI/Bank Transfer/Card |
| transaction_reference | Required for non-cash (proposed) |
| recipient | Char — vendor or employee |
| source_of_funds | ORG_BANK / ORG_CASH / EMPLOYEE_PERSONAL / … |
| status | POSTED / REVERSED |
| recorded_by / recorded_at | |
| idempotency_key | unique nullable |
| reversed_by / reversed_at / reversal_reason | Director reverse metadata |
| is_retrospective | Bool — EX07 evidence path |

**Deletion:** never hard-delete. Reverse only.

**Do not** FK to student `Payment`.

### 2.7 ExpensePaymentSequence — **Implemented (P018-B4 / `finance.0017`, C59)**

Annual EXPPAY counter; `select_for_update` allocation pattern.

### 2.8 ExpenseAttachment — **Implemented (P018-B2 / C55 D-P018-19/20/21)**

`expense` FK PROTECT; optional **`expense_payment`** FK (B4 proof links); `document_type`; private `file`; `original_filename`; `content_type`; `byte_size`; `uploaded_by`/`at`; `is_active`. PDF/JPEG/PNG/WebP ≤5MB; max 10 per expense. **Storage:** private local filesystem in test/dev; **durable object storage production blocker** (D-P018-20).

### 2.9 RecurringExpense — **Implemented (P018-B5 / `finance.0018`, C61–C62)**

`recurring_number` `REC-YYYY-####`; centre PROTECT + snapshots; category PROTECT + snapshots; title; description; vendor_name/contact; amount_type FIXED/VARIABLE; expected_amount; frequency MONTHLY/QUARTERLY/HALF_YEARLY/ANNUALLY/CUSTOM; custom_interval_days; schedule_anchor_date; start_date; end_date null; next_due_date; status ACTIVE/PAUSED/RETIRED; created/updated actors.

No auto generation. Expected amount is a planning estimate only.

### 2.10 RecurringExpenseOccurrence — **Implemented (P018-B5 / C61–C62)**

recurring FK PROTECT; period_key; series_index; due_date; original_due_date; expected_amount_snapshot; status PENDING/GENERATED/SKIPPED; OneToOne expense PROTECT null until generated; skip/generate metadata; unique (recurring, period_key) and (recurring, series_index).

### 2.10b RecurringExpenseSequence / RecurringExpenseChangeHistory — **Implemented (C61–C62)**

Annual REC counter; append-only CREATED/CONFIG_REVISED/PAUSED/RESUMED/RETIRED history with pause interval dates.

### 2.11 ExpenseChangeHistory — Candidate

Audited amendment trail if amendment workflow approved (FeeChangeRequest analogue).

### 2.12 Reimbursement entities — Candidate only

Only if D-P018-16 approved: e.g. `ExpenseReimbursementSettlement` linking employee-funded expense to org payout payment. **Not required to invent in B1.**

---

## 3. Entity relationship diagram (proposed)

```mermaid
erDiagram
    User ||--o{ ExpenseCategory : audits
    ExpenseCategory ||--o{ Expense : classifies
    Centre ||--o{ Expense : "owns (proposed)"
    User ||--o{ Expense : created_by
    Expense ||--o{ ExpenseApprovalHistory : "append-only"
    Expense ||--o{ ExpensePayment : settles
    Expense ||--o{ ExpenseAttachment : documents
    ExpensePayment ||--o{ ExpenseAttachment : "optional proof"
    User ||--o{ ExpensePayment : recorded_by
    ExpenseSequence ||--|| Expense : "allocates year"
    RecurringExpense ||--o{ RecurringExpenseOccurrence : schedules
    RecurringExpenseOccurrence |o--o| Expense : "manual link"
    Centre ||--o{ RecurringExpense : owns

    %% Candidate / unapproved
    %% ExpenseChangeHistory, ReimbursementSettlement, ExpensePaymentSequence
```

**Legend:** **Implemented:** `ExpenseCategory`, `Centre`, `ExpenseSequence`, `Expense`, `ExpenseAttachment` (B2A), `ExpenseApprovalHistory` (B3A), `ExpensePaymentSequence`, `ExpensePayment` (B4A). **Proposed:** recurring, reimbursement settlement entities.

---

## 4. Lifecycle diagrams (proposed)

### 4.1 Ordinary create → approve (unpaid)

```mermaid
stateDiagram-v2
    [*] --> DRAFT: create
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> APPROVED: approve (not creator)
    PENDING_APPROVAL --> REJECTED: reject
    REJECTED --> DRAFT: correct (open)
    APPROVED --> APPROVED: unpaid obligation
```

### 4.2 Partial → full payment

```mermaid
flowchart LR
    A[APPROVED unpaid] --> B[POSTED pay 1]
    B --> C[PARTIALLY_PAID]
    C --> D[POSTED pay 2]
    D --> E[FULLY_PAID]
```

### 4.3 Payment reversal

```mermaid
flowchart LR
    P[POSTED payment] --> R[REVERSED by Director]
    R --> O[Outstanding recalculated]
```

### 4.4 Already-paid organization (EX07)

```mermaid
flowchart TD
    C[Create expense + ORG_ALREADY_PAID] --> P[Attach payment proof]
    P --> S[Submit PENDING_APPROVAL]
    S --> A[Approve or Reject]
    A -->|Approve| OK[Obligation recognized; payment evidence retained]
    A -->|Reject| REC[Cash outflow still reported for reconciliation]
```

### 4.5 Employee-funded (candidate)

```mermaid
flowchart TD
    E[Employee pays vendor] --> X[Expense EMPLOYEE_FUNDED]
    X --> AP[Approval]
    AP --> R[Reimbursement settlement open]
    R --> OP[Org payment to employee]
```

Org-funded cash remains **zero** until reimbursement payment posts.

### 4.6 Recurring occurrence

```mermaid
flowchart LR
    RE[RecurringExpense] --> OCC[Create occurrence period]
    OCC --> EXP[Manual Expense]
    OCC -.->|duplicate period| BLOCK[Reject / warn]
```

### 4.7 Amendment (open)

Requires separate approval — not assumed.

---

## 5. Money and indexing notes

- Use `Decimal` everywhere; reuse `quantize_money` discipline.
- Prefer Decimal(12,2) for expense amounts (larger than fee Decimal(10,2) if capital/rent needs headroom) — **open confirm**.
- Derived payment classification **not persisted** unless later approved.
- No unapproved production indexes beyond those listed as proposals.

---

## 6. Reusable existing infrastructure

| Existing | Use |
| --- | --- |
| `FeeFollowUpSequence` pattern | ExpenseSequence |
| `FeeChangeRequest` / follow-up events | Approval + amendment patterns |
| `reverse_payment` | Expense payment reverse semantics |
| `common.money` / `quantize_money` | Presentation + math |
| `business_today` Asia/Kolkata | Dates |
| Design system / shell nav | Expenses sidebar (EX21) |
| Student `Payment` | **Do not reuse** |

---

## 7. Explicit non-goals for this document

- Does not replace migration truth for **implemented** B1/B2 models (`0014`/`0015`) — verify `apps.finance.models` when in doubt.
- No seed categories.
- Payment nodes **implemented** B4A (`0017`). Recurring/reimbursement nodes remain **proposed** until B5+ acceptance.
