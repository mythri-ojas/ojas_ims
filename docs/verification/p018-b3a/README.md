# P018-B3A — Expense Approval Acceptance Checkpoint

**Task:** OjasIMS-R1-P018-B3A
**Result:** **ACCEPTED** — **P018-B3 COMPLETE** (authorized scope)
**Decisions:** **C57** (B3 architecture auto-accept), **C58** (consolidated acceptance)
**Placement:** `apps.finance`
**Migration:** `finance.0016_expense_approval_foundation`

---

## 1. Previous checkpoint

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| Parent HEAD | `d335122` P018-B2 |
| B2 regression | **776 passed** |
| Working tree at start | Clean |

## 2. Automatically approved decisions (C57)

| ID | Approved option |
| --- | --- |
| D-P018-10 | Withdraw PENDING→DRAFT by creator/submitter; mandatory reason; keep EXP number |
| D-P018-11 | REJECTED→DRAFT reopen; resubmit via existing submit; increment `submission_version` |
| D-P018-12 | Dir/Admin cancel APPROVED unpaid→CANCELLED; mandatory reason |
| D-P018-13 | **DEFERRED** (approved amendments) |
| D-P018-14 | Self-decision block: creator / submitter / incurred_by cannot approve or reject |

Defaults: optional approve remarks; mandatory reject/withdraw/cancel reasons; no payment creation.

## 3. Schema inventory

### Expense (additive)
`approved_by/at`, `rejected_by/at`, `rejection_reason`, `cancelled_by/at`, `cancellation_reason`, `submission_version`.

### ExpenseApprovalHistory
`expense` PROTECT, `event_type` (SUBMIT/WITHDRAW/APPROVE/REJECT/REOPEN/CANCEL), `from_status`, `to_status`, `submission_version`, `actor`, `acted_at`, `reason`, `amount_snapshot`, `centre_id_snapshot`, unique `idempotency_key`, `metadata`.

**Absent:** ExpensePayment, approved money amendments (D-P018-13).

## 4. Transition matrix (summary)

| From | To | Who |
| --- | --- | --- |
| DRAFT | PENDING_APPROVAL | Create roles (submit/resubmit) |
| PENDING_APPROVAL | DRAFT | Creator/submitter withdraw |
| PENDING_APPROVAL | APPROVED | Dir/Admin; not self |
| PENDING_APPROVAL | REJECTED | Dir/Admin; not self; reason required |
| REJECTED | DRAFT | Creator/submitter or Dir/Admin reopen |
| APPROVED | CANCELLED | Dir/Admin unpaid cancel |

## 5. Acceptance

| Metric | Count |
| --- | ---: |
| Named scenarios B3-001… | **160 PASS** |
| FAIL / BLOCKED | **0 / 0** |
| E2E A–N | **PASS** (M = browser pack) |

## 6. Regression

| Item | Actual |
| --- | --- |
| Previous (B2) | 776 |
| Collected / passed | **794 / 794** |
| Django check | OK |
| makemigrations --check | No changes |

## 7. Browser

**12 screens × 7 widths = 84** combinations. Overflow **0**. Console **0**. Evidence: `browser-results.json`, `screenshots/`.

## 8. Financial semantics

Approved obligation = sum of current `APPROVED` amounts in authorized centres. Draft/pending/rejected are not approved. No payment / cash outflow in B3. EX07 claim approval does not fabricate payments.

## 9. Production safety

ISSUANCE False · EXTERNAL False · VOID_READY True · SYNTHETIC False · fee activation / live MOT blocked · Neon untouched · durable object storage still a release blocker · **P018-B4 not started**.

## 10. STOP

P018-B3 complete. Do not start payments. Do not push/merge/deploy.
