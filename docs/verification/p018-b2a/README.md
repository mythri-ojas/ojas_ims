# P018-B2A — Expense Creation Acceptance Checkpoint

**Task:** OjasIMS-R1-P018-B2A
**Result:** **ACCEPTED** — **P018-B2 COMPLETE** (authorized scope)
**Decisions:** **C55** (B2 architecture auto-accept), **C56** (consolidated acceptance)
**Placement:** `apps.finance`
**Migration:** `finance.0015_expense_creation_foundation`

---

## 1. Previous checkpoint

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| Parent HEAD | `cb91d1b` (P018-CF docs stub; foundation at `8d9b4ac`) |
| CF regression | **748 passed** |
| B1A | `f2862bc` / 727 passed (earlier) |
| Working tree at start | Clean after CF |

## 2. Automatically approved decisions (C55)

See `docs/DECISION_LOG.md` C55. Highlights: D-P018-06 submit-time EXP numbering; D-P018-08/09 draft edit & submit; D-P018-19/20/21 attachments; D-P018-25/26 dates; D-P018-30 view=create roles; D-P018-32 `is_capital`; EX07 claim metadata only (no payment posting).

## 3. Schema inventory

### ExpenseSequence
`year` (unique), `next_value`, timestamps.

### Expense
`expense_number` (nullable until submit), `centre` PROTECT + `centre_code_snapshot` / `centre_name_snapshot`, `category` PROTECT + `category_name_snapshot` / `category_code_snapshot`, title, description, expense_date, due_date, vendor block, amount Decimal(12,2), optional GST/tax fields, `documents_available`, `missing_document_reason`, `backdated_reason`, `approval_status` (DRAFT/PENDING_APPROVAL/…), `funding_classification`, `is_capital`, actors, `submitted_*`, timestamps.

### ExpenseAttachment
`expense` PROTECT, `document_type`, private `file`, `original_filename`, `content_type`, `byte_size`, `uploaded_by`/`at`, `is_active`.

**Absent:** ExpensePayment, ExpenseApprovalHistory, RecurringExpense.

## 4. Acceptance matrix

| Metric | Count |
| --- | ---: |
| Named scenarios B2-001…B2-150 | **150 PASS** |
| FAIL / BLOCKED | **0 / 0** |
| E2E A–L | **PASS** (K = browser pack) |

## 5. Regression

| Item | Actual |
| --- | --- |
| Previous (CF) | 748 |
| Collected / passed | **776 / 776** |
| Failed | 0 |
| Django check | OK |
| makemigrations --check | No changes |

## 6. Browser

**10 screens × 7 widths = 70** combinations. Overflow **0**. Console errors **0**. Screenshots under `screenshots/`. Results: `browser-results.json`.

Screens: expense_list, filtered, create, edit draft, detail draft, detail pending, categories, search empty, drafts filter, create validation.

## 7. EX07 / retrospective limitation

`ORG_ALREADY_PAID` and `EMPLOYEE_FUNDED` store claim metadata and require proof where applicable. **No** organization cash movement / `ExpensePayment` in B2. EX07 is **partially** implemented.

## 8. Production safety

ISSUANCE False · EXTERNAL False · VOID_READY True · SYNTHETIC False · fee activation / live MOT blocked · Neon untouched · no operational expense seeds · durable object storage for attachments remains a release blocker · **P018-B3 not started**.

## 9. STOP

P018-B2 complete for authorized scope. Do not start approval/payment. Do not push/merge/deploy.
