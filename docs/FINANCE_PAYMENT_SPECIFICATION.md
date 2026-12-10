# Finance and Payment Management Specification

**Tasks:** OjasIMS-R1-P015-A · P015-B1 · P015-B2 · P015-B2A · **P015-B2F**
**Branch:** `feature_1`
**P015-B2A HEAD:** `40cd679`
**Status:** **P015-B1–B4A accepted (C26–C30)**. MOT receipts: **C31** + **P016-B1A–B4A accepted**. **P017 COMPLETE for R1 development (C33–C48)**: schedules, dues, follow-ups, workspace, dashboard. Authoritative Payment/Receipt ledger unchanged. Operational ACTIVE activation still fail-closed. External MOT register **pending**. Refunds deferred. Not production-ready for live MOT or operational schedule activation.

## P015-B1 implementation notes (C26)

| Area | Delivered |
| --- | --- |
| Course fee | Nullable `Course.standard_fee` Decimal(10,2); Admin/Director only; no invented backfill |
| Snapshot | `Admission.standard_fee_at_admission` set on create when course fee configured; existing rows stay null |
| Payment | `finance.Payment` PROTECT→Admission; `PAY-YYYY-####` (pads ≥4; continues past 9999); POSTED/REVERSED |
| Modes | Cash / UPI / Bank Transfer / Card; non-cash reference required |
| Dates | Default today; future rejected; **backdating not approved** (current date only) |
| Calculations | `apps/finance/services.py` — net paid (POSTED only), outstanding, Unpaid/Partial/Fully Paid/No Fee Due |
| Collect UI | `/finance/admissions/<id>/collect/` — Admin/Director/Finance |
| Safeguards | Lock `agreed_fee` after any payment; block cancel when payment history exists; admin delete disabled |
| Migrations | `courses.0004_course_standard_fee`, `admissions.0002_…`, `finance.0001_initial` |
| Concurrency | `select_for_update` + unique payment_number + idempotency_key; SQLite tests ≠ PostgreSQL proof |

## P015-B2 implementation notes (C27)

| Area | Delivered |
| --- | --- |
| Initial payment | Optional on New Admission / enquiry conversion via `InitialPaymentForm` + `create_admission_with_optional_payment` |
| Reuse | Same `record_payment` service; no second payment model; no zero-value payment rows |
| Permissions | Offer/process only when **manage admissions ∩ collect payments** (Admin/Director). Manager create without payment; Finance Collect Payment only |
| Atomicity | Outer `transaction.atomic`: admission (+ enquiry CONVERTED) then payment; failure rolls all back |
| Lock order | Capacity check → insert admission → `select_for_update(admission)` inside `record_payment` (do not lock Batch after Admission) |
| Dashboard | Today’s total/cash/online from POSTED `payment_date=local today`; batch-wise by current `admission.batch`; Latest Admissions payment status via annotations |
| View finance | `can_view_dashboard_finance` = payment-view roles (same as admission view) |
| Out of scope (still) | B8 UI; reverse/refund; MOT receipts; dues follow-ups; backdating |

### Historical collection attribution (P015-B2F / C28 — implemented)

| Topic | Implementation |
| --- | --- |
| Field | Nullable `Payment.batch_at_payment` → `batches.Batch` (`PROTECT`, related_name `payments_attributed`) |
| New payments | `record_payment` sets snapshot from **locked** `admission.batch` only (never request/frontend input) |
| Existing rows | Migration leaves `NULL` = **unknown historical attribution** (current admission batch is **not** treated as verified history; no inferred backfill) |
| Dashboard | Batch-wise groups by `batch_at_payment`; nulls appear as **Unallocated Historical Collections**; attributed + unallocated = total |
| Protection | Model `save` freezes snapshot after insert; admin readonly; no form field; raw SQL/`QuerySet.update` remain DB-level gaps |
| Batch transfer | Admission may still move batches; prior payments keep original `batch_at_payment`; new payments capture the new batch |
| Migration | `finance.0002_payment_batch_at_payment` additive |
| Future | Supports P016 receipt history and P019/P020 reporting inputs; faculty entitlement still needs separate compensation rules beyond batch snapshot alone |

### Acceptance baselines

| Check | Result |
| --- | --- |
| P015-B1A | **165 passed** |
| P015-B2 / B2A | **182 passed**, 0 failed, 0 skipped (`config.settings.test`); 17 new tests in `test_initial_payment_dashboard.py` |
| P015-B2F / B2FA | **195 passed**, 0 failed, 0 skipped; `test_batch_at_payment.py` (13) + migration `0002` |
| Migrations | B2 none; B2F `finance.0002_payment_batch_at_payment` |
| Historical backfill | Verified: 0 inferred; unknown = all pre-existing rows (NULL); new posts require snapshot |
| Transfer scenario | ₹5,000 retains Batch A; after transfer ₹3,000 → Batch B; paid ₹8,000; collections split correctly |
| PostgreSQL concurrency | **Pending** — not claimed from SQLite |
| Safeguards | Fee lock, cancel-with-history block, payment admin no-delete/no-add, snapshot freeze, backdating blocked |
| P021 dependency | DB privilege hardening / triggers for true snapshot immutability (app-level freeze only today) |

---

## 1. Business purpose

Record and control fee contracting and cash/online collections against admissions so staff can:

- See catalogue (standard) course fees when approved.
- Contract an individual `agreed_fee` per admission (already live).
- Post initial and installment payments against an admission.
- Compute total paid, outstanding balance, and payment status on the server using `Decimal`.
- Request and approve agreed-fee changes after payment (B8).
- Preserve financial history for audit and future receipts (B6 / P016).

Out of scope for P015 (even after approval unless separately authorized): expenses, faculty compensation, GST tax invoices, payment gateways, card/UPI credential storage, profit accounting, certificate fees.

---

## 2. Baseline verification (P015-A)

| Check | Result |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `27d11b8` — `feat(admissions): implement admission management and batch capacity enforcement` |
| Working tree at Phase A start | Clean; ahead of `origin/feature_1` by 3 |
| `manage.py check` (`config.settings.test`) | 0 issues |
| `makemigrations --check --dry-run` | No changes detected |
| Pytest | **148 collected, 148 passed**, 0 failed, 0 skipped |
| DB isolation | SQLite `:memory:`, empty host (verified) |
| Prompt “147” baseline | Superseded by P014A (+1 historical-batch edit test → **148**) |
| Production | Not contacted |

---

## 3. Existing architecture

### 3.1 Implemented

| Piece | Evidence |
| --- | --- |
| `Admission.agreed_fee` | `DecimalField(10,2)`, min `0.01`, required; fee baseline, not amount paid (C25) |
| Admission ACTIVE/CANCELLED | Director-only cancel; no hard delete |
| Dashboard Total / Latest Admissions | ACTIVE only; payment panels unavailable |
| Role `FINANCE` | Exists on `accounts.User`; enquiry/course **view** only today |
| Money principle | C8 — decimal, server-side, historically preserved once finance exists |
| Intended home for payments | Empty `apps.finance` (P13) |

### 3.2 Missing / stub

| Piece | Status |
| --- | --- |
| `Course.standard_fee` | Absent (B3 remainder) |
| `finance.Payment` | No model / migrations |
| `finance.Receipt` / `ReceiptSequence` | P016-B1 / C31 — numbering foundation; no auto-issue yet |
| Fee change request workflow | B8 open |
| Payment services / forms / URLs | None |
| Dashboard collections / dues | Explicit unavailable copy |
| `audit` financial events | Empty app |
| Accountant role label | Not present; closest is Finance (B15) |

### 3.3 Prototype reference (not production rules)

`docs/reference/frontend_v2/`: Cash / Online / Multi Payment; due = agreed − successful payments using `Number`; receipt `MOT` + sequence after 1463 in browser; required initial payment on admission create. **Do not copy** `localStorage`, demo fees, Multi Payment as a single opaque mode, or float math.

### 3.4 Deferred / approval-dependent

B3 fee column remainder, B6 receipt start/reset, B8 fee-change actors (resolved C29), B10 profit labels, B11 GST, B15 Accountant mapping, overpayment policy, refund/reversal workflow, cancel-after-payment financial clearance, payment identifier format.

---

## 4. Proposed Release 1 financial architecture (minimum)

Reuse existing apps:

| Concern | Home |
| --- | --- |
| Catalogue fee | `courses.Course.standard_fee` (proposed) |
| Contracted fee | Existing `admissions.Admission.agreed_fee` |
| Optional catalogue snapshot | Proposed `Admission.standard_fee_at_admission` |
| Posted money movements | Proposed `finance.Payment` |
| Fee change governance | Proposed `finance.FeeChangeRequest` |
| Official receipts | Proposed `finance.Receipt` in **P016** (dependency B6) |
| Dues follow-ups / daily collections UI | Derive from Payment + Admission; full Action Centre deferred to P020 unless pulled in |
| Expenses / faculty payout | **P018-A/C49** architecture + **P018-B1/B1A C50–C51** Category Master accepted; expense transactions/payments not implemented. Do not reuse student `Payment`/MOT for expense outflows. Faculty payout stays **P019** (EX20). See `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md`. |

```text
Course 1──* Admission 1──* Payment
                │              │
                │              └──○ Receipt (P016)
                └──* FeeChangeRequest
```

All monetary fields: `Decimal` only. Aggregates (total paid, outstanding, status) are **computed**, never independently editable columns.

---

## 5. Entity relationship (proposed)

```mermaid
erDiagram
  Course ||--o{ Admission : enrols
  Batch ||--o{ Admission : contains
  Enquiry ||--o| Admission : converts
  Admission ||--o{ Payment : collects
  Admission ||--o{ FeeChangeRequest : governs
  Payment ||--o| Receipt : documents
  User ||--o{ Payment : collected_by
  User ||--o{ FeeChangeRequest : requested_by
  User ||--o{ FeeChangeRequest : reviewed_by

  Course {
    string name
    string course_code
    decimal standard_fee
  }
  Admission {
    string admission_number
    decimal agreed_fee
    decimal standard_fee_at_admission
    string status
  }
  Payment {
    string payment_number
    decimal amount
    date payment_date
    string mode
    string status
    string external_reference
  }
  FeeChangeRequest {
    decimal previous_agreed_fee
    decimal proposed_agreed_fee
    string status
  }
  Receipt {
    string receipt_number
  }
```

---

## 6. B3 — Standard course fee proposal

### 6.1 Field

| Attribute | Proposal |
| --- | --- |
| Name | `standard_fee` |
| Type | `DecimalField(max_digits=10, decimal_places=2)` |
| Null | **Nullable initially** until business supplies amounts for all active courses (**pending**) |
| Blank | Allowed while null |
| Validators | If set: `>= 0.01` (reject zero and negative) |
| Edit permissions | Same as Course manage (C22): Admin, Manager, Counsellor, Coordinator, Director, Receptionist — **Finance view-only** unless B15 changes this |
| Default | None — **do not invent** catalogue amounts; **do not auto-assign 0.00** |

### 6.2 Existing course migration strategy

1. Additive migration on `courses.Course` only.
2. No backfill of fabricated fees.
3. Optional data migration **only** after business provides an approved fee table.
4. UI: show “Not set” when null; admission forms must not invent a default agreed fee from a missing catalogue price.
5. When set, UI may **suggest** agreed fee = standard fee; user may still enter a different agreed fee (discount/premium rules pending).

### 6.3 Admission snapshot (recommended)

| Field | Proposal |
| --- | --- |
| `standard_fee_at_admission` | `DecimalField(10,2)`, null/blank | Snapshot of `Course.standard_fee` at create time (null if course fee unset) |

**Rule:** Changing `Course.standard_fee` later must **never** mutate `Admission.agreed_fee` or historical snapshots.

### 6.4 Unrelated B3 fields

Duration, category, description remain **out of scope**.

### 6.5 Pending approvals (B3)

| ID | Question |
| --- | --- |
| **P015-B3-1** | Approve adding nullable `Course.standard_fee`? |
| **P015-B3-2** | Supply fee amounts for existing eight courses, or leave null until set in UI? |
| **P015-B3-3** | Approve `standard_fee_at_admission` snapshot on Admission? |
| **P015-B3-4** | May agreed fee exceed standard fee (premium)? Must it be ≤ standard (discount-only)? |

---

## 7. Admission fee architecture

| Concept | Source | Notes |
| --- | --- | --- |
| Current standard course fee | `Course.standard_fee` | Catalogue; editable by course managers |
| Historical standard snapshot | `Admission.standard_fee_at_admission` | Optional; frozen at create |
| Individual agreed fee | `Admission.agreed_fee` | **Contract**; already required |
| Discount | Derived display: `standard_fee_at_admission − agreed_fee` when snapshot exists and agreed ≤ standard | Not a stored column unless approved |
| Total paid | Sum of **POSTED** payments (net of reversals — see §13) | Computed |
| Outstanding | `agreed_fee − net_paid` | Computed; do not silently clamp negatives |
| Payment status | UNPAID / PARTIALLY_PAID / FULLY_PAID | Computed |

### 7.1 Agreed fee validation (proposed)

- Keep min `0.01` for new/edited contracts unless zero-fee admissions are separately approved.
- Do **not** assume agreed ≤ standard without **P015-B3-4**.
- After any POSTED payment exists, **block** direct `agreed_fee` edits on the admission form; require Fee Change Request (B8).
- Before first payment, admission manage roles may edit `agreed_fee` on the existing edit endpoint (proposed).

---

## 8. Proposed Payment model (`finance.Payment`)

**Do not create during Phase A.**

| Field | Purpose | Django type | Req | Default | Validation / constraints | Existing | Approval |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | Surrogate PK | BigAutoField | Yes | Auto | — | None | Standard |
| `payment_number` | Internal unique id | CharField(20), unique, editable=False | Yes | Generated | Immutable after create; unique DB | None | **P015-ID** |
| `admission` | Owns the debt | FK `admissions.Admission`, `PROTECT`, related_name=`payments` | Yes | — | Must exist; cancel rules §17 | None | Standard |
| `amount` | Money collected (this row) | DecimalField(10,2) | Yes | — | `>= 0.01`; ≤ outstanding when overpay blocked | None | **P015-OV** |
| `payment_date` | Business date of receipt of funds | DateField | Yes | — | Not future (proposed); backdate rules **P015-DATE** | None | **P015-DATE** |
| `mode` | Collection channel | CharField + choices | Yes | — | See §11 | None | **P015-MODE** |
| `external_reference` | Bank/UPI/card network ref | CharField(64), blank | Cond. | `""` | Required if mode ≠ CASH (proposed) | None | **P015-REF** |
| `status` | Posting lifecycle | CharField + choices | Yes | `POSTED` | POSTED / REVERSED | Live | **C30** |
| `remarks` | Staff note | TextField blank | No | `""` | Max length practical | None | Standard |
| `collected_by` | Authenticated recorder | FK User `SET_NULL` null | No | request.user | Server-set only | None | Standard |
| `created_at` | System create time | DateTimeField auto_now_add | Yes | Now | App timezone | None | Standard |
| `updated_at` | Last mutation (e.g. reverse) | DateTimeField auto_now | Yes | — | — | None | Standard |
| `reversed_at` | When reversed | DateTimeField null | No | null | Set on reverse only | Live | **C30** |
| `reversed_by` | Who reversed | FK User `PROTECT` null | No | null | Required when REVERSED | Live | **C30** |
| `reversal_reason` | Mandatory on reverse | TextField blank | Cond. | `""` | Required when REVERSED | Live | **C30** |
| `idempotency_key` | Duplicate submit guard | CharField(64) null unique | No | null | Optional client/server token | None | **P015-IDEM** |

**on_delete:** `PROTECT` on Admission — never lose payment history when cleaning admissions.
**Deletion:** No permanent delete of payment rows in staff UI or services.

### 8.1 Indexes / constraints (proposed)

- Unique `payment_number`.
- Index `(admission, payment_date)`, `(status, payment_date)`, `(mode, payment_date)`.
- Optional unique `(admission, external_reference)` where reference non-blank — **pending** (may block legitimate reuse).

---

## 9. Payment identifier proposal

Distinguish three identifiers:

| Kind | Example / style | Owner | Mutable |
| --- | --- | --- | --- |
| Admission id | `ADM-YYYY-####` | Admissions (live) | No |
| Internal payment id | **Proposed** `PAY-YYYY-####` | Finance | No |
| External txn ref | Bank/UPI string | Payment.external_reference | Correctable under reverse/re-entry rules |
| Official receipt | **B6** e.g. `MOT1464` | Receipt (P016) | No once issued |

### 9.1 Generation (proposed, not finalized)

- Server-side only, inside `transaction.atomic`.
- Pattern aligned with enquiry/admission year sequences: `PAY-YYYY-####`.
- Unique constraint + IntegrityError retry.
- **Do not claim PostgreSQL concurrency safety from SQLite tests alone.**

**Pending:** **P015-ID** — approve `PAY-YYYY-####` vs another format.

---

## 10. Initial payment workflow

### Scenario A — Payment during admission create

1. Validate admission fields (existing P014 rules).
2. Optional payment block: amount, date, mode, reference.
3. Single `transaction.atomic`: create Admission → create Payment(s) → (later) Receipt in P016.
4. If payment validation fails, **roll back** the entire admission create (no orphan admission without intended payment when user submitted both).
5. If payment section left empty and **direct admission without payment** is approved (**P015-INIT**), persist admission only — **never** insert amount `0`.

### Scenario B — Payment against existing admission

1. Load ACTIVE admission (policy for CANCELLED: reject new collections — **P015-CAN**).
2. Recompute outstanding **inside** lock.
3. Create Payment via shared service.

### Shared service (proposed)

```text
record_payment(admission, amount, payment_date, mode, external_reference, *, user, idempotency_key=None) -> Payment
```

Used by admission-create optional path and Collect Payment form. Conversion-from-enquiry create reuses the same helper when initial payment submitted.

---

## 11. Installment payments

- One Admission → many Payment rows.
- Multiple payments same calendar date allowed.
- Partial payments allowed until outstanding ≤ 0 under overpay policy.
- Final settlement = payment that brings net_paid to agreed_fee (status FULLY_PAID).
- Multiple modes over time allowed (cash then UPI, etc.).
- **No installment schedule entity** unless separately approved.
- Duplicate protection: CSRF + optional idempotency key + server re-validation of outstanding.

Prototype “Multi Payment” (cash+online on one form): **recommend** either two Payment rows in one atomic transaction, or defer multi-split UI (**P015-MODE**).

---

## 12. Payment modes (proposed)

| Mode | Label | Counts as | External ref |
| --- | --- | --- | --- |
| `CASH` | Cash | Cash collections | Optional |
| `UPI` | UPI | Online collections | Required (proposed) |
| `BANK_TRANSFER` | Bank Transfer | Online collections | Required (proposed) |
| `CARD` | Card | Online collections | Required (proposed) |

**Do not store** card PAN/CVV, bank passwords, or UPI PINs — reference tokens / UTR / RRN only.
**No payment gateway** in P015.

Dashboard “Today’s Collections”: valid POSTED totals by `payment_date = today` (cash/online; batch-wise via `batch_at_payment`). Separately: gross recorded, reversal adjustments (by `reversed_at` local day), and net recorded activity (C30).

---

## 13. Payment date and time

| Concept | Field |
| --- | --- |
| Actual payment date | `payment_date` (DateField, business calendar) |
| Record creation | `created_at` (DateTimeField, `TIME_ZONE`) |
| Recorder | `collected_by` |

### Proposed rules (need **P015-DATE**)

| Rule | Proposal |
| --- | --- |
| Current-date | Allowed |
| Backdated | Allowed for authorized collect roles (or Admin/Director only — choose) |
| Future date | **Reject** |
| Correction of date | Via controlled reverse + separate `record_payment` (C30); no Admin amount/date rewrite |
| Timezone | Use Django `TIME_ZONE` for “today” buckets |

Do not silently introduce restrictions without approval.

---

## 14. Financial calculation rules (centralized)

Proposed module: `apps/finance/services/balances.py` (name illustrative).

```text
net_paid(admission) = Σ amount for payments where status == POSTED
                     (REVERSED rows are excluded entirely; do not subtract again)
  (equivalent: sum POSTED only if reverse flips status and excludes from sum)

outstanding(admission) = agreed_fee − net_paid(admission)

payment_status(admission):
  if net_paid <= 0: UNPAID
  elif outstanding > 0: PARTIALLY_PAID
  elif outstanding == 0: FULLY_PAID
  else: OVERPAID  # only if policy allows; else prevent
```

- Use `Decimal` exclusively.
- Do not store editable `total_paid` / `outstanding` columns.
- **Zero-fee admissions:** not supported while `agreed_fee` min is `0.01` unless **P015-ZERO** approves.
- **Cancelled admissions:** retain historical net_paid; new POSTED payments blocked (proposed); outstanding may remain for reporting; refund obligations separate (§17).
- **Never** silently clamp negative outstanding to zero — surface as data error / overpayment incident.

---

## 15. Overpayment policy (pending **P015-OV**)

**Recommendation:** Block any new POSTED payment whose amount `>` current outstanding (computed under `select_for_update` on the admission row).

| Scenario | Recommended behavior |
| --- | --- |
| Simultaneous final-seat-style double pay | First commits; second fails validation inside lock |
| Fee reduction after payment | Fee change cannot set agreed_fee `< net_paid` without refund/reversal first |
| Refunds | Separate approved workflow; not automatic overpay credit |
| Existing inconsistent balances | Repair via reverse + re-post; no silent clamp |

Server-side only; UI hints are not authorization.

---

## 16. B8 — Fee Change Request model (implemented — P015-B3 / C29)

| Field | Type | Notes |
| --- | --- | --- |
| `admission` | FK PROTECT | Target |
| `original_agreed_fee` | Decimal(10,2) | Snapshot from locked admission at request |
| `proposed_agreed_fee` | Decimal(10,2) | `>= 0`; must be `>= net_paid`; must differ from current |
| `reason` | TextField | Required |
| `requested_by` | FK User PROTECT | Server-set; Counsellor only |
| `requested_at` | DateTime auto | |
| `status` | PENDING / APPROVED / REJECTED | Terminal once approved/rejected |
| `reviewed_by` | FK User PROTECT null | Admin/Director |
| `reviewed_at` | DateTime null | |
| `review_remarks` | TextField blank | Required on reject |

Migration: `finance.0003_fee_change_request`. Constraints: non-negative fees; one PENDING per admission (partial unique).

### Workflow rules (live)

1. Before payment history: direct edit of `agreed_fee` allowed for admission manage roles (unchanged).
2. After any payment history: admission edit form locks fee; Counsellor creates FeeChangeRequest.
3. Only Admin or Director approve/reject (Manager/Finance excluded).
4. On approve (atomic, admission-first lock): revalidate original fee + net paid; `apply_agreed_fee_from_approval`; mark APPROVED; derived payment status updates.
5. One PENDING request per admission at a time.
6. Stale PENDING: approval blocked; reviewer may reject; proposed fee is not rewritten.
7. Self-approval/self-review disallowed.
8. Concurrent payment + approval: lock admission; re-validate proposed ≥ net_paid inside transaction.
9. Admission edit, Django admin readonly after payments, and no client bypass flag.

Historical payments, `batch_at_payment`, and dashboard collections are unchanged by fee approval (not a collection event).

---

## 17. Payment correction and reversal (implemented — P015-B4 / C30)

| Need | Live rule |
| --- | --- |
| Wrong amount / mode / reference / duplicate | Director marks payment `REVERSED` with mandatory reason; optional replacement via separate `record_payment` |
| Preserve originals | Never hard-delete; amount/identifier/date/mode/ref/remarks/`batch_at_payment` frozen |
| Reversal vs refund | Reversal = accounting correction; **not** a refund (refund deferred) |
| Permissions | Reverse: **Director only**. Admin/Finance collect but cannot reverse |

Fields: `reversed_by` (PROTECT), `reversed_at`, `reversal_reason`. Constraint `finance_payment_reversal_metadata_consistent`. Migration `finance.0004_payment_reversal_metadata`.

Reporting (same local day, distinct from valid POSTED collections):

- **Gross recorded collections** — sum by original `payment_date` (includes later-reversed)
- **Reversal adjustments** — sum of REVERSED amounts by actual `reversed_at` local date (payment-time batch / unallocated)
- **Net recorded activity** — gross − adjustments (may be negative; not clamped)

No permanent payment deletion. No REVERSED→POSTED restore.

---

## 18. Admission cancellation after payment (pending **P015-CAN**)

Current P014: Director POST cancel → CANCELLED; payments do not exist yet.

| Situation | Proposal |
| --- | --- |
| No payments | Keep current Director cancel |
| Partial / full payment | Still allow CANCELLED **status** only after acknowledging financial state; **do not** auto-delete or auto-reverse payments |
| Outstanding dues | Remain visible on cancelled admission for reporting |
| Refund obligations | Manual / future refund workflow; block cancel until cleared **only if** business requires (**choose**) |
| Receipts | Preserve (P016); reprints allowed; reversed payments’ receipts marked void |

Do not silently change cancel today; Phase B must implement the approved variant explicitly.

---

## 19. Receipt integration (P016 / C31)

Authoritative detail: **`docs/PAYMENT_RECEIPT_SPECIFICATION.md`**.

**Live (P016-B1 / B2):**

- `ReceiptSequence` MOT next=**20270**; `Receipt` OneToOne Payment; `create_official_receipt`.
- Format `MOT`+integer (no fixed width); never reset; OV-002 not used.
- **B2:** When `receipt_issuance_is_active()`, `record_payment` issues MOT in the same TX (admission→payment→sequence→receipt). Default **disabled**. Live needs ENABLED + EXTERNAL_REGISTER_VERIFIED + VOID_INTEGRATION_READY. Synthetic tests may use SYNTHETIC_ALLOWED without claiming external verification.
- Idempotent payment retries never allocate a second MOT and never backfill historical payments.
- **P016-B4:** `reverse_payment` voids associated ISSUED receipt atomically (`void_official_receipt`). Historical payments without receipts retain prior reverse behavior.
- Payment history shows MOT + Issued/VOID; confirmations include MOT when issued; reverse confirmation includes VOID when applicable.
- Receipt row is the durable issuance/VOID audit (audit app still empty; structured logs for reverse/void).
- Print/download: Director/Admin/Finance (B3).
- External paper/register collision verification **pending** before live cutover.

**Still deferred:** Live cutover; B11 tax lines; legacy backfill (forbidden by C31); refunds.

---

## 20. Role-permission matrix (proposed — do not implement in Phase A)

Map “Accountant” → existing **`FINANCE`** role until B15 adds a distinct label (**P015-B15**).

| Action | Director | Admin | Manager | Counsellor | Coordinator | Finance | Receptionist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| View fee summary / payment history | Y | Y | Y | Y | Y | Y | Y |
| Record initial / installment payment | Y | Y | Y | ? | ? | Y | ? |
| Request fee change (after pay) | Y | Y | Y | Y | Y | N | N |
| Approve / reject fee change | Y | Y | ? | N | N | N | N |
| Reverse payment | Y (C30) | N | N | N | N | N | N |
| Authorize refund | Y | ? | N | N | N | N | N |
| View daily collections | Y | Y | Y | Y | Y | Y | Y |
| Generate / reprint receipt (P016) | Y (C31 print) | Y | N | N | N | Y (Finance) | N |
| Edit Course.standard_fee | per C22 manage | | | | | N | per C22 |

`?` = must be decided in **P015-PERM**. Default recommendation: payment write = Admin, Manager, Director, Finance, Coordinator; Counsellor/Receptionist view-only for money write unless approved.

Server `role_required` on every endpoint; hidden buttons are not authorization.

---

## 21. Proposed UI specifications (design system only — no files in Phase A)

Tokens: Midnight Navy `#071B36`, Ocean Teal `#167D83`, Plus Jakarta Sans headings, Inter body, Bootstrap 5.3, ₹ formatting.

| Surface | Content |
| --- | --- |
| Admission detail — fee summary | Agreed fee, standard (snapshot/current), net paid, outstanding, status badge |
| New Admission — optional initial payment | Amount, date, mode, reference; summary due preview (server recompute on submit) |
| Collect Payment | Dedicated form or modal from detail; CSRF POST |
| Payment history | Table: number, date, mode, amount, ref, status, collector |
| Status indicators | Unpaid / Partial / Paid badges (teal/navy/neutral — avoid indigo prototype) |
| Fee change request | Form: current fee, proposed, reason |
| Fee change approval | Queue list + approve/reject with remarks |
| Reversal confirm | POST confirm with mandatory reason |

Responsive: verify 320 / 375 / 390 / 768 / 1024 / 1440 / 1920 in Phase B.

---

## 22. Dashboard integration plan

| Metric | Rule |
| --- | --- |
| Admission payment status (Latest Admissions) | Computed status per admission |
| Total agreed fees | Sum `agreed_fee` for ACTIVE (reporting scope pending) |
| Valid collections | Sum POSTED `amount` in period (unchanged C27) |
| Gross recorded | Sum original amounts by `payment_date` (includes later-reversed) |
| Reversal adjustments | Sum REVERSED amounts by `reversed_at` local day |
| Net recorded activity | Gross − adjustments (may be negative) |
| Outstanding | Sum positive outstanding for ACTIVE |
| Today’s collections | POSTED where `payment_date` = local today |
| Batch-wise cash / online | Group by `admission.batch`, split by mode |

**Never** count agreed fees as collections. **Never** label collections − expenses as profit (B10). Unrelated Action Centre items stay for P020.

---

## 23. Transaction and concurrency strategy

| Operation | Strategy |
| --- | --- |
| Payment create | `atomic`; `select_for_update` admission; re-read outstanding; insert payment |
| Concurrent payments | Lock order: **Admission row first**, then payment insert |
| Duplicate submit | Idempotency key unique + UI disable; CSRF |
| Admission + initial payment | One atomic block |
| Fee approval | Lock admission; validate pending request; update fee |
| Reversal | Lock admission + payment row; set REVERSED |
| Cancel admission | Lock admission; enforce P015-CAN rules; do not cascade-delete payments |

SQLite tests do not prove PostgreSQL race outcomes. Document remaining risk until Neon/staging concurrency tests exist.

---

## 24. Migration strategy (proposed — no files in Phase A)

| Migration | Contents |
| --- | --- |
| `courses.0004_…` | Add nullable `standard_fee` |
| `admissions.0002_…` | Optional `standard_fee_at_admission`; possibly no change to `agreed_fee` |
| `finance.0001_…` | `Payment` (+ indexes/constraints) |
| `finance.0002_…` | `FeeChangeRequest` (if B8 in same Phase B) |
| Receipts | `finance.000x` in P016 after B6 |

Forward-only additive; no rewrite of applied migrations; preserve Course/Faculty/Batch/Enquiry/Admission rows; no production connection during tests; rollback = reverse migrations only on empty/non-prod with care for money rows.

Backfill: course fees only from approved list; payments none (new).

---

## 25. Security and audit

- `@login_required` + explicit finance permission helpers (new), not login-only.
- CSRF on all POSTs.
- Amounts, modes, admission ids validated server-side; ignore tampered hidden fields.
- `payment_number` / receipt numbers not client-supplied.
- Fee approval cannot be forged via admission edit.
- Do not log full mobile, full payment payloads, or external refs in verbose logs.
- No financial records in `localStorage` / `sessionStorage`.
- Prefer writing financial events into `audit` when that app is specified; until then retain `collected_by` / fee-request actors on rows.

---

## 26. Testing strategy (Phase B)

Automated (`config.settings.test`): course fee validation; agreed fee lock after payment; initial + installment payments; modes/refs; Decimal outstanding/status; overpay; duplicate/idempotency; fee request approve/reject; unauthorized fee edit; reversal; cancel-after-payment; Finance role matrix; dashboard totals; migration upgrade from P014A; historical preservation.

Concurrency: document SQLite limits; optional PostgreSQL job later.

Browser: all seven viewports for list/detail/collect/fee-change/validation/dashboard; keyboard; no horizontal page scroll; throwaway DB only.

Preserve full 148+ regression suite; do not weaken tests.

---

## 27. Pending business approvals (checklist)

| ID | Topic |
| --- | --- |
| P015-B3-1..4 | Standard fee field, backfill, snapshot, agreed vs standard rule |
| P015-ID | Internal payment number format |
| P015-INIT | Allow admission without initial payment? |
| P015-MODE | Final mode list; Multi Payment = two rows? |
| P015-REF | External ref mandatory for non-cash? |
| P015-DATE | Backdate who / future reject / date correction |
| P015-OV | Block overpayment? |
| P015-ZERO | Zero-fee admissions? |
| P015-B8 / SELF | Approvers; self-approval |
| P015-REV | Reverse path delivered as P015-B4/C30; refund model still open |
| P015-CAN | Cancel rules when money exists |
| P015-RCP-TIME | Receipt at post vs print; P015↔P016 coupling |
| P015-PERM / B15 | Write roles; Accountant = Finance? |
| B6 | MOT start number and reset |
| B10 / B11 | Profit labels / GST — stay open |

Existing open IDs B3 (fee remainder), B6, B8, B10, B11, B15 remain until resolved.

---

## 28. Acceptance criteria (for a future approved Phase B)

- [ ] Approved subset of pending IDs closed in DECISION_LOG as Confirmed
- [ ] Additive migrations only; P014 data intact
- [ ] Payments use Decimal; outstanding/status computed
- [ ] Server permissions on all finance endpoints
- [ ] No fabricated dues; no localStorage money
- [ ] Receipt MOT not invented if B6 still open
- [ ] Full regression green under `config.settings.test`
- [ ] Responsive checks documented

---

## 29. Phase B implementation plan (after explicit approval)

Suggested slices (stop between slices if required):

1. **B3-narrow-fee:** `Course.standard_fee` (+ optional admission snapshot) + Course UI.
2. **Payment core:** model, number generator, `record_payment`, Collect Payment UI, admission fee summary, history.
3. **Admission create optional initial payment** (if P015-INIT/Atomic approved).
4. **Dashboard collections / dues KPIs** replacing unavailable panels.
5. **B8 FeeChangeRequest** — implemented in P015-B3 / C29 (locks remain; approval path live).
6. **Reversal** — implemented P015-B4 / C30 (awaiting B4A).
7. **P016 Receipts** only after B6.

Do **not** start Phase B until the user approves scope and pending decisions.
