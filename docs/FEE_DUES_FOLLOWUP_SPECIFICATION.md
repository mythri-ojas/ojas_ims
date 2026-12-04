# Fee Dues, Installment Scheduling and Follow-up Specification (P017)

**Tasks:** OjasIMS-R1-P017-A · **P017-B1…B2.5A ACCEPTED** · **P017-B2A ACCEPTED (local)** · **P017-B3.1 / B3.1A ACCEPTED (local)** · **P017-B3.2 / B3.2A ACCEPTED (local)**
**Status:** Architecture **COMPLETE** (C33–**C45**). **B3.1–B3.4A ACCEPTED**: foundation, ops, interactions/promises, closure/automatic settlement/reopen. **B3.5 IMPLEMENTED (uncommitted)**: unified Fee Dues workspace tabs/filters/summary/mobile (**WS01–WS12** / C45); B3A not yet authorized. Operational ACTIVE activation remains **fail-closed** (RC16 / **OD22**). Dues dashboard KPIs remain **B4** (**OD21**).
**Branch context:** `feature_1` after P017-B2A `b4d51eb`; B3.1A evidence in `docs/verification/p017-b3-1/`.

---

## 1. Executive summary

P017 adds **admission-level fee due schedules**, **deterministic installment payment allocation**, **overdue / due-today / upcoming classification**, and a **fee-specific follow-up workspace** on top of existing P015/P016 financial truth.

Authoritative money remains:

| Concept | Source |
| --- | --- |
| Agreed fee | `Admission.agreed_fee` |
| Valid paid | Sum of `Payment` rows with status **POSTED** |
| Outstanding | `agreed_fee − valid paid` (Decimal) |
| Receipts | Documentation of payments; **VOID** does not create a second ledger |

Fee schedules and follow-ups **must not** invent collections. They classify and chase the outstanding balance already defined by finance services.

Eleven business requirements (**FD-01…FD-11**) are confirmed as **C33**. Additional architecture decisions (**D-P017-01…17**) are confirmed as **C34**. P017-B1 implements outstanding listing. **P017-B2.1** implements the schedule/installment database foundation only.

---

## 2. Previous checkpoint verification (actual)

| Check | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `bb39a73770f0b5fcb80eda5f2ad09db8ac3565c5` |
| Message | `feat(receipts): integrate automatic VOID with payment reversals and complete receipt acceptance` |
| Working tree | Clean |
| vs origin | Ahead **2** |
| P016 status | Development complete (B1–B4A); live MOT not production-ready |
| `RECEIPT_ISSUANCE_ENABLED` | Default **False** (`base.py`) |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | Default **False** |
| `RECEIPT_VOID_INTEGRATION_READY` | Default **True** (`base.py`); **False** under `config.settings.test` |
| Baseline suite | **332** discovered / passed (`config.settings.test`) |

---

## 3. Approved business decisions (FD-01…FD-11)

Mapped to proposed decision log entry **C33** (do not duplicate conflicting rules).

| ID | Requirement |
| --- | --- |
| **FD-01** | Fee due dates are configured **manually** per admission. |
| **FD-02** | Flexible **multiple installments** with individual due dates. |
| **FD-03** | Unpaid scheduled amount becomes **overdue after** its due date (local calendar date; no grace). |
| **FD-04** | **Director, Admin, Counsellor** may configure fee due schedules. |
| **FD-05** | All **authorized management staff** may perform fee follow-ups (exact role set → **D-P017-14**). |
| **FD-06** | Fee follow-ups have an **assigned** responsible staff member. |
| **FD-07** | Outcomes: Contacted, Not Reachable, Promised to Pay, Rescheduled, Disputed, Closed. |
| **FD-08** | **Manual** follow-ups only in R1 (no SMS/WhatsApp/email/Celery). |
| **FD-09** | After approved fee change or payment reversal: recalculate outstanding; **flag schedules for review**; **do not** auto-redistribute installment amounts. |
| **FD-10** | Dashboard: Outstanding amount, Overdue amount, Due today, Pending students/admissions, Fee follow-ups. |
| **FD-11** | At **zero outstanding**, auto-close **active** fee follow-ups; preserve history. |

Related preserved decisions: **C26** (outstanding), **C29** (fee change), **C30** (reversal), **C31** (receipt VOID on reverse), **C21** (enquiry follow-up patterns — reuse patterns only, not data).

---

## 4. Existing architecture findings

### 4.1 Reusable financial core (`apps.finance`)

- `net_paid`, `outstanding_balance`, `payment_status_for`, `admission_financial_summary`
- `record_payment` (admission → payment → optional receipt sequence)
- `reverse_payment` + `void_official_receipt` (admission → payment → receipt)
- `FeeChangeRequest` approve/reject with admission-first locking
- `Payment.batch_at_payment` historical attribution
- Receipts: MOT snapshots; VOID metadata; no collection impact

### 4.2 Admissions

- Student fields on `Admission` (no separate Student entity — **P11**)
- Cancel blocked when financial history exists
- Detail already shows fee summary + payment/receipt history

### 4.3 Enquiry follow-up (pattern only)

- Active schedule on `Enquiry.next_follow_up_at` / `assigned_to`
- History rows: `EnquiryFollowUp` (completed interactions)
- Workspace: today / overdue / upcoming buckets (C21)
- **Fee follow-ups must be separate models/workflows** (different domain)

### 4.4 Dashboard

- Dues Follow-ups KPI and Action Centre: **unavailable** placeholders (C18)
- Collections KPIs live for payment-view roles

### 4.5 Permissions (actual roles)

`ADMIN`, `MANAGER`, `FINANCE`, `COUNSELLOR`, `COORDINATOR`, `DIRECTOR`, `RECEPTIONIST`

Payment collect: Admin / Director / Finance. Reverse: Director only. Fee-change request: Counsellor. Approve: Admin / Director.

### 4.6 App boundary recommendation

**Keep P017 entities in `apps.finance`.**
Justification: schedules, allocations, and fee follow-ups are financial-operations concerns already colocated with Payment/Receipt/FeeChangeRequest (**P13**). A new Django app is **not** justified for R1.

Audit: continue durable domain rows + structured logs until `audit` app has an event model.

---

## 5. Authoritative financial calculations

```
valid_paid      = Σ Payment.amount WHERE status = POSTED AND admission = A
outstanding     = Admission.agreed_fee − valid_paid
```

- Use `quantize_money` / Decimal CENT.
- Negative outstanding = **integrity exception** (surface; do not clamp) — same spirit as existing `payment_status_for`.
- REVERSED payments excluded from valid_paid.
- Receipt ISSUED/VOID never adjusts valid_paid.
- Schedule “remaining” amounts are **allocation overlays**, not a second cash ledger.

### Terminology

| Term | Definition |
| --- | --- |
| Outstanding balance | Unpaid portion of current agreed fee |
| Scheduled outstanding | Unpaid portion of **active** installment lines |
| Overdue amount | Unpaid scheduled amount with `due_date < local_today` |
| Due today | Unpaid scheduled amount with `due_date = local_today` |
| Upcoming dues | Unpaid scheduled amount with `due_date > local_today` |
| Unscheduled balance | `max(0, outstanding − scheduled_outstanding)` for active schedules |
| Schedule review required | Lifecycle flag after fee change / reverse / discrepancy |
| Follow-up due | Staff follow-up task whose **follow-up date** ≤ local today/now policy |

**Rules:** Fee due date ≠ staff follow-up date. Unscheduled balance is **never** overdue. Fully paid installment is never overdue.

---

## 6. Outstanding fee workspace (proposed)

Central listing (future B1) over ACTIVE admissions in authorized financial scope, with optional CANCELLED rows that retain outstanding (display separately; do not invent new cancel rules).

**Suggested columns:** admission number, student, mobile, course, batch, agreed fee, valid paid, outstanding, overdue, next installment due, follow-up owner, next follow-up date, schedule review status, actions.

**Filters:** search, course, batch, payment status, due classification, assignee, review status.

**Actions:** view admission; view/configure schedule (authorized); record follow-up; collect payment (**existing** `collect_payment` only); resolve review.

Do not build a parallel payment form.

---

## 7. Fee schedule architecture (**implemented P017-B2.1**)

### 7.1 Structure

**`finance.FeeSchedule` (header) + `finance.FeeInstallment` (lines)** in `apps.finance`.

Rationale: revision/supersede needs a header version; lines need ordered amounts/dates; review metadata fits the header independently of lifecycle status.

Migration: `finance.0006_fee_schedule_foundation` (additive; depends on `finance.0005_receipt_mot_numbering`). No historical schedule backfill.

### 7.2 `FeeSchedule` fields (actual)

| Field | Type | Notes |
| --- | --- | --- |
| id | BigAutoField PK | |
| admission | FK PROTECT → Admission | `related_name=fee_schedules` |
| version | PositiveInt ≥ 1 | Unique per admission |
| status | Char | **DRAFT / ACTIVE / SUPERSEDED / CANCELLED** (`FeeScheduleStatus`) |
| supersedes | FK PROTECT self, null | Prior version; same-admission validated in `clean()` |
| revision_reason | Text blank | Mandatory in `clean()` when supersedes set or version > 1 |
| agreed_fee_snapshot | Decimal(10,2) ≥ 0 | Historical `Admission.agreed_fee` at baseline — **not** live |
| valid_paid_baseline_snapshot | Decimal(10,2) ≥ 0 | POSTED paid already accounted before schedule — **not** live |
| outstanding_baseline_snapshot | Decimal(10,2) ≥ 0 | Must equal agreed − paid baseline (`clean()`) |
| total_scheduled_amount | Decimal(10,2) ≥ 0 | Sum of installment commitments; ≤ outstanding baseline (`clean()`) |
| baseline_last_payment | FK PROTECT → Payment, null | Highest-PK POSTED payment included in baseline (summary pointer; durable membership is `FeeScheduleBaselinePayment`) |
| activated_at / activated_by | DateTime / FK PROTECT null | Activation audit |
| superseded_at | DateTime null | |
| cancelled_at / cancelled_by / cancellation_reason | | Cancellation metadata |
| review_required | Bool indexed | **Independent of status** (ACTIVE may still need review) |
| review_reason / review_flagged_at | | Current review flag evidence |
| review_resolved_by / review_resolved_at / resolution_remarks | | Resolution metadata (services later) |
| remarks | Text blank | |
| created_by | FK PROTECT | |
| updated_by | FK SET_NULL null | |
| created_at / updated_at | | |

**Constraints:** unique `(admission, version)`; partial unique one `ACTIVE` per admission; version ≥ 1; money fields ≥ 0.

**Indexes:** `(admission, status)`; `(status, review_required)`; `(review_required, review_flagged_at)`.

### 7.3 `FeeInstallment` fields (actual)

| Field | Type | Notes |
| --- | --- | --- |
| id | BigAutoField PK | |
| schedule | FK PROTECT → FeeSchedule | `related_name=installments` |
| sequence | PositiveInt ≥ 1 | Unique per schedule; FIFO tie-break |
| installment_number | Char blank | Optional display label |
| amount | Decimal(10,2) ≥ 0.01 | Immutable commitment for this version |
| due_date | Date | Manual; **past dates structurally allowed** (no DB ban) |
| past_due_date_reason | Text blank | Required by future create services when due_date < today (D-P017-06) |
| remarks | Text blank | |
| created_by | FK PROTECT | |
| created_at | | |

**No** stored `paid_amount` / `outstanding_amount` / Paid/Overdue status fields.

**Constraints:** unique `(schedule, sequence)`; sequence ≥ 1; amount ≥ 0.01. **No** unique on `(schedule, due_date)`.

**Ordering / FIFO foundation:** `due_date ASC`, `sequence ASC`, `id ASC`.

**Indexes:** `(due_date)`; `(schedule, due_date, sequence)`.

### 7.4 Lifecycle (stored vs calculated)

**Stored (schedule status):** DRAFT → ACTIVE → SUPERSEDED or CANCELLED.

**Review Required:** boolean metadata on header — **not** a lifecycle status value (ACTIVE + `review_required=True` is valid).

**Calculated later (installment, never sole status field):** Upcoming | Due Today | Overdue | Partially Paid | Paid — and combinations. Not implemented in B2.1.

---

## 8. Scheduling approach comparison

| | **Option A — Schedule entire agreed fee** | **Option B — Schedule remaining outstanding** |
| --- | --- | --- |
| Initial payments | Must allocate prior POSTED into installments | Natural: schedule only remainder |
| Historical admissions | Needs back-allocation story | Simpler: schedule what remains |
| Fee change / reverse | Discrepancy vs full fee common | Discrepancy vs remainder still possible |
| Complexity | Higher | Lower |

**Approved (C34):** **Option B** — schedule the **remaining outstanding** at schedule baseline/activation; permit **partial scheduling** so unscheduled balance can exist (**D-P017-01/02**). Baseline snapshots + optional `baseline_last_payment` preserve the pre-schedule paid boundary (B2.1).

Do **not** auto-derive due dates from admission/batch/course dates (FD-01).

### Validation policies (approved)

- Past due dates allowed with mandatory reason + audit (**D-P017-06**) — reason field present; service enforcement in B2.2.
- Multiple installments same date allowed with deterministic ordering (**D-P017-07**) — model Meta ordering supports FIFO.
- Reschedule / revision reason mandatory (**D-P017-05**) — model `clean()` + future revision service.

---

## 9. Payment allocation

### 9.1 Policy options

| Option | Description |
| --- | --- |
| A | Earliest due date first (tie-break: sequence, then id) |
| B | Manual installment selection only |
| C | Earliest-due-first default + approved manual override |

**Approved (C34 / D-P017-03):** FIFO to earliest unpaid installment (due_date → sequence → id). **P017-B2.3 implemented** in `apps/finance/fee_allocation.py`. Manual override not approved for R1.

### 9.2 Worked example (earliest-due-first)

Agreed 15000; paid 5000; outstanding 10000.
Schedule: 4000 (15 Dec), 3000 (30 Dec), 3000 (15 Jan).
Pay +2000 → Inst1 remaining **2000**; Inst2 **3000**; Inst3 **3000**; valid paid **7000**; outstanding **8000**.
On 20 Dec: overdue **2000**; due today **0**; upcoming **6000**.

### 9.3 Persisted `FeeScheduleBaselinePayment` + `PaymentAllocation` (**P017-B2.3**)

#### `FeeScheduleBaselinePayment`

| Field | Notes |
| --- | --- |
| schedule | FK PROTECT → FeeSchedule |
| payment | FK PROTECT → Payment |
| captured_at | auto_now_add |
| captured_by | FK PROTECT → User |

Unique `(schedule, payment)`. Same-admission is a **cross-record invariant** (service + `clean()`; not a DB composite FK). Amount derived from immutable `Payment.amount` (no duplicate snapshot column). A payment may appear in baselines of different schedule versions.

#### `PaymentAllocation`

| Field | Notes |
| --- | --- |
| payment | FK PROTECT |
| installment | FK PROTECT |
| amount | Decimal(10,2) ≥ 0.01 |
| allocated_at | auto_now_add |
| status | ACTIVE / REVERSED |
| created_by | FK PROTECT |
| reversed_at / reversed_by / reversal_reason | REVERSED metadata (consistent check constraint) |

Schedule/admission derived via `installment.schedule` (no redundant FKs). Unique `(payment, installment)` for one-pass FIFO. Valid totals use ACTIVE rows whose Payment is still POSTED.

**DB constraints:** positive amount; reversal metadata consistency; unique payment+installment; PROTECT FKs.

**Transactional aggregate invariants (services):** same admission; POSTED eligible; not baseline member; current ACTIVE schedule; Σ alloc ≤ payment; Σ alloc ≤ installment; no duplicate on retry; superseded schedules excluded from current totals.

Allocation rows **never** increase dashboard collections / valid paid.

**Baseline capture:** `capture_fee_schedule_baseline_payments` under Admission lock; POSTED identity only (not timestamps). Stale draft snapshots are not silently overwritten on operational path. Ordinary callers cannot treat capture as activation. Verification-only path for isolated tests.

**FIFO service:** `allocate_payment_fifo` — due_date → sequence → id. Partial installments OK. Unscheduled remainder has **no** fake installment / no allocation row. No-op for DRAFT / no schedule / baseline members. `review_required` ACTIVE: payment collection succeeds; installment attribution skipped pending **B2.4** policy.

**Integration:** inside `record_payment` same outer atomic TX after payment save, before receipt; idempotent retries return early and never re-allocate or retrospectively allocate historical payments.

---

## 10. Overdue / due-today rules

- Local date via Django timezone / `localdate()`.
- Due D: before D → Upcoming; on D → Due Today; after D with remaining > 0 → Overdue.
- No grace period (approved).
- Use **remaining unpaid scheduled** amounts, not original face if partially paid.
- **Review Required** schedules: recommendation — still compute overdue for visibility but **badge** review; whether overdue KPI includes them → **D-P017-08**.

---

## 11. Fee-change integration (FD-09)

On approve (existing C29 service):

1. Update `agreed_fee`; recompute outstanding.
2. Preserve payments, receipts, prior schedule versions.
3. If active schedule `total_remaining ≠ outstanding` (within Decimal tolerance): set **REVIEW_REQUIRED**, store discrepancy metadata.
4. **Do not** rewrite installment amounts automatically.

Example: agreed 15000→12000; paid 5000; outstanding 7000; remaining scheduled 10000 → discrepancy 3000 → review.

Unreconciled review: recommendation — include overdue from schedule lines still, show discrepancy separately on listings (**D-P017-08**).

---

## 12. Payment reversal and receipt VOID (FD-09 + C30/C31)

On `reverse_payment`:

1. Payment REVERSED; receipt VOID if ISSUED.
2. valid_paid ↓; outstanding ↑.
3. Reverse ACTIVE allocations for that payment (status REVERSED); recompute installment remainders.
4. Flag schedule **REVIEW_REQUIRED** (do not auto-redistribute amounts).
5. Receipt snapshots unchanged; VOID ≠ second financial adjustment.

Auto-reopen follow-ups: **not** approved — see §16 / **D-P017-12**.

---

## 13. Schedule review workflow (proposed)

**Triggers:** fee decrease/increase, payment reversal, allocation inconsistency, manual flag.

**Resolution actions (authorized schedule configurators):** revise schedule (new version superseding old), cancel active schedule, accept discrepancy with remarks (rare — needs approval), or create replacement schedule for remaining outstanding.

**B2.1 choice:** header fields (`review_required`, reason, flagged/resolved metadata) + immutable prior schedule versions. Separate `FeeScheduleReviewEvent` **not** created (would need further approval if multi-event history density requires it).

---

## 14. Fee follow-up architecture

### 14.1 Cardinality recommendation (not approved)

**One active `FeeFollowUp` task per admission** + many `FeeFollowUpInteraction` history rows (mirrors enquiry pattern; operational clarity). Optional installment FK on interactions only (**D-P017-09**).

### 14.2 Proposed `FeeFollowUp` (active task)

admission (unique among OPEN), assigned_to, follow_up_due_at (date or datetime — **align with enquiry datetime?** recommend **date+optional time**), status OPEN/CLOSED, latest_outcome, promised_pay_date, promised_amount (optional), next_follow_up_at, closed_by/at, closure_reason, auto_closed bool, created/updated actors/timestamps.

### 14.3 Proposed `FeeFollowUpInteraction`

follow_up FK, outcome (FD-07), remarks, promised_pay_date/amount, next_follow_up_at, performed_by, performed_at. **Append-only.**

### 14.4 Outcome rules (proposed defaults — confirm **D-P017-11**)

| Outcome | Remarks | Next FU | Promised date | Task |
| --- | --- | --- | --- | --- |
| Contacted | Required | Optional | No | Remains open if next set |
| Not Reachable | Required | Required | No | Open |
| Promised to Pay | Required | Optional | Required | Open; **no Payment created**; **no installment due change** |
| Rescheduled | Required | Required | No | Open; **no installment reschedule** |
| Disputed | Required | Optional | No | Open; management visibility; **no fee/cancel change** |
| Closed | Required | No | No | Closed; **does not mark paid** |

### 14.5 Ownership (FD-06)

- Assign on create; My Follow-ups queue.
- Reassign: recommend Admin/Director/Manager only (**D-P017-10**); performers cannot freely steal peers’ queues.
- Inactive assignee: surface unassigned/review queue.

### 14.6 Automatic closure (FD-11)

When outstanding becomes **0.00** after payment, fee decrease, or other authorized op:

- Close OPEN tasks; `auto_closed=True`; system closure reason; preserve assignee history.
- Prefer **same DB transaction** as financial write when feasible; else reliable post-commit with reconciliation job later (R1: same TX preferred).
- No fabricated human actor.

### 14.7 Reopened outstanding after auto-close (**D-P017-12**)

**Recommendation (not approved):** do **not** resurrect closed tasks. Create a **new** OPEN follow-up **unassigned** (or assign previous owner) **only after** explicit policy; until then place admission in **Schedule/Follow-up Review** queue after reversal. Preserve prior closure history.

Manual close while outstanding remains: **D-P017-13**.

---

## 15. Workspaces and admission detail

### Fee follow-up workspace

My / All authorized / Due today / Overdue FU / Upcoming / Promised / Disputed / Closed history / Review required.
Separate **installment overdue** from **follow-up overdue** labels.

### Admission detail (proposed sections)

Fee summary (existing) + overdue/due today/upcoming/unscheduled + schedule table + review warning + follow-up owner/next + history — without removing payment/receipt/fee-change panels. Prefer collapsible sections.

### Navigation recommendation (**D-P017-17**)

**Option A — dedicated “Fee Dues” sidebar item** (visible to dues-view roles).
Alt: under Finance. Avoid burying only under Admissions.

---

## 16. Dashboard metrics (FD-10)

| Metric | Definition (proposed) |
| --- | --- |
| Outstanding amount | Σ outstanding for admissions in scope (ACTIVE; CANCELLED with balance per policy) |
| Overdue amount | Σ unpaid scheduled remainders with due_date < today (respect **D-P017-08**) |
| Due today | Σ unpaid scheduled remainders due today |
| Pending students | **Label as “Admissions with outstanding”** until unique person identity exists (P11 / **D-P017-15**) |
| Fee follow-ups | Recommend primary count = **OPEN follow-ups due today or overdue**; secondary = all OPEN (**D-P017-16**) |

Action centre cards: installments due today, overdue installments, FU due today, overdue FU, promised pay due, schedule review required — deterministic order; drill-down URLs must match listing counts.

Keep unavailable copy until B4 implements live figures (no fake zeros).

---

## 17. Proposed role matrix (for approval)

| Capability | Dir | Admin | Mgr | Fin | Cou | Coord | Rec |
| --- | --- | --- | --- | --- | --- | --- | --- |
| View outstanding / schedules | Y | Y | Y | Y | Y | Y | Y* |
| Configure / revise schedules | Y | Y | N | N | Y | N | N |
| Resolve schedule review | Y | Y | ? | N | Y | N | N |
| Perform fee follow-ups | Y | Y | Y | ? | Y | Y | N |
| Assign / reassign FU | Y | Y | Y | N | N | N | N |
| Collect payment | Y | Y | N | Y | N | N | N |
| Reverse / print receipt | existing | existing | — | print | — | — | — |
| Dashboard dues KPIs | payment-view roles | | | | | | |

\*Receptionist: view-only if in ADMISSION_VIEW; **not** follow-up performer under recommendation.
`?` = **D-P017-14** (is Finance/Manager “management staff” for FD-05?).

**Do not** expand collect/reverse/print via follow-up permission.

---

## 18. Entity relationship (actual + deferred)

```
Admission 1—* Payment 1—0..1 Receipt
Admission 1—* FeeChangeRequest
Admission 1—* FeeSchedule 1—* FeeInstallment          ← implemented P017-B2.1
FeeSchedule 0..1→ Payment (baseline_last_payment)     ← implemented P017-B2.1
FeeSchedule *—* Payment via FeeScheduleBaselinePayment ← implemented P017-B2.3
Payment 1—* PaymentAllocation *—1 FeeInstallment      ← implemented P017-B2.3
Admission 0..1 active FeeFollowUp 1—* FeeFollowUpInteraction  ← deferred B3
User ← FKs (created_by, activated_by, cancelled_by, review_resolved_by, …)
```

Deletion: **PROTECT** on Admission/Payment/FeeSchedule/FeeInstallment financial FKs; Django admin add/delete disabled for schedule models (read-only diagnostic). No ordinary UI delete of history.

**Indexes (actual B2.1):** FeeSchedule `(admission, status)`, `(status, review_required)`, `(review_required, review_flagged_at)`; FeeInstallment `(due_date)`, `(schedule, due_date, sequence)`. Unique constraints cover version and sequence lookups.

---

## 19. Migration strategy (P017-B2.1 executed)

- Additive only: `finance.0006_fee_schedule_foundation`.
- No historical due dates fabricated; new tables start empty.
- Existing admissions remain valid **without** a schedule.
- Schedules created only by future B2.2 services (not in B2.1).
- Isolated upgrade verification: seed payment under `0005`, apply `0006`, preserve Admission/Payment; schedules=0.
- Fresh isolated migrate OK. **Not** applied to Neon/dev/production databases.
- No edits to previously applied migrations.

---

## 20. Transaction / lock ordering (recommended for later services)

Preserve admission-first financial locks:

1. **Admission** (`select_for_update`) — always first for same-admission money ops
2. FeeChangeRequest (when fee-change path)
3. Payment (collect/reverse)
4. Receipt (issue/void) — no ReceiptSequence lock on reverse/void
5. FeeSchedule (create/activate/revise/reconcile) then FeeInstallment rows in deterministic PK/sequence order
6. PaymentAllocation (B2.3) in deterministic order
7. FeeFollowUp (B3 closure when outstanding hits zero)

Do **not** reverse this order relative to existing `record_payment` / `reverse_payment`.
B2.1 does **not** modify those services.
PostgreSQL concurrency still **unverified** (production gate). SQLite tests ≠ row-lock proof.

---

## 21. Security

- Server-side role checks (`common.permissions` helpers — add dues-specific).
- CSRF + POST for state changes; IDOR on admission/schedule/follow-up PKs.
- Never trust client outstanding/overdue/allocation totals.
- Escape remarks; minimize logging of full mobiles.
- No localStorage authority.
- Preserve B19/P021 hardening dependency.

---

## 22. UI/UX specifications (textual)

Reuse design tokens, shell, INR formatting, status chips, `ojas-content-card`, table-wrap containment.

| Screen | Layout notes |
| --- | --- |
| Outstanding workspace | Filter bar + responsive table; stack cards ≤390 |
| Schedule form | Dynamic installment rows; live sum vs outstanding; confirm |
| Review workspace | Discrepancy banner; side-by-side scheduled vs outstanding |
| Follow-up workspace | Bucket cards (today/overdue/upcoming) like enquiry FU |
| Interaction form | Outcome-driven required fields; clear “does not collect payment” |
| Dashboard | Replace unavailable dues KPIs with live metrics in B4 only |

Viewports: 320, 375, 390, 768, 1024, 1440, 1920 — no page-level horizontal scroll.

---

## 23. Audit requirements

Durable rows for schedule versions, allocations, follow-up interactions, review resolutions, auto-closures (reason + triggering payment/fee-change id). Actor/timestamp server-side. No ordinary delete.

---

## 24. Acceptance scenarios (future — not executed)

| ID | Theme | Depends on open decisions? |
| --- | --- | --- |
| A | No schedule | — |
| B | Single due date | — |
| C | Multiple installments | — |
| D–F | Partial / multi / early pay | Allocation **D-P017-03** |
| G–I | Due today / overdue / paid after due | — |
| J | Unscheduled balance | **D-P017-02** |
| K–L | Fee ↓ / ↑ | Review policy |
| M–N | Reverse + VOID | — |
| O | Review resolve | — |
| P–T | Follow-up outcomes | **D-P017-11** |
| U | Auto-close at zero | — |
| V | Reopen after reverse | **D-P017-12** |
| W–X | Unauthorized | — |
| Y–Z | Duplicate / concurrent | — |
| AA | Dashboard = listing | Metric defs |
| AB–AC | Historical / cancel+history | — |
| AD | Same person multiple admissions | Identity **D-P017-15** |

---

## 25. Testing strategy (future phases)

- Unit: overdue buckets, allocation waterfall, discrepancy flagging, auto-close.
- Integration: record_payment / reverse_payment / approve_fee_change + schedule/FU.
- Permissions matrix tests.
- Dashboard vs listing reconciliation.
- Responsive manual matrix.
- PostgreSQL concurrency later (not claimed from SQLite).

P017-A creates **no** new app tests.

---

## 26. Implementation roadmap

| Phase | Scope |
| --- | --- |
| **P017-B1** | Outstanding queries, listing, filters, link to existing collect payment, permissions, tests |
| **P017-B2.1** | **COMPLETE** — FeeSchedule + FeeInstallment models, constraints, indexes, additive migration, model tests A–X foundation |
| **P017-B2.2** | Schedule configuration services/UI (create/revise/activate); past-due reason enforcement; permissions wiring |
| **P017-B2.3** | FeeScheduleBaselinePayment + PaymentAllocation + FIFO + record_payment integration (**B2.3A ACCEPTED**) |
| **P017-B2.4 / B2.4A** | Reconciliation RC01–RC16: allocation reverse Option A, review events, fee-change integration, review workspace, empty replacement drafts, activation foundation (**ACCEPTED**) |
| **P017-B2.5 / B2.5A** | Installment balances / due-today / overdue / aging (**OD01–OD22** / **C39**); `finance.0009` watermarks; Fee Dues cards/filters; admission/schedule installment views (**ACCEPTED**; activation still fail-closed) |
| **P017-B2A** | Final installment lifecycle acceptance + activation readiness assessment (**ACCEPTED locally**; gate remains BLOCKED; PG concurrency NOT EXECUTED) |
| **P017-B3.1 / B3.1A** | Fee follow-up database foundation (**C41** / FU01–FU12) — models/migration `0010` (**ACCEPTED**; no services/UI) |
| **P017-B3.2 / B3.2A** | Follow-up create/numbering/assignment/metadata + Fee Dues links (**ACCEPTED**; evidence `docs/verification/p017-b3-2/`) |
| **P017-B3.3 / B3.3A** | Interactions & payment promises (**ACCEPTED**; `0012`) |
| **P017-B3.4 / B3.4A** | Closure / settlement / reopen (**ACCEPTED**; `0013` / C44) |
| **P017-B3.5 / B3A** | Unified Fee Dues workspace (**WS01–WS12** / C45) + consolidated acceptance (**C46**) — **ACCEPTED** |
| **P017-B4** | Dashboard dues KPIs + action centre (not started) |
| **P017-B4A** | End-to-end acceptance + checkpoint (after B4) |

**Dependencies:** Approve Decision Register before B2/B3. B1 can start with outstanding listing using existing services only (no schedule model) after P017-A approval.

Suggested intermediate checkpoints: B1A after listing; B2A after schedules; B3A after follow-ups; B4A final.

---

## 27. Decision register (additional — approved as **C34**)

| ID | Question | Approved decision | Impact | Status |
| --- | --- | --- | --- | --- |
| D-P017-01 | Schedule basis | Schedule **remaining outstanding** only | B2 | Approved (C34) |
| D-P017-02 | Partial scheduling | **Yes** — show unscheduled balance separately | B2 | Approved (C34) |
| D-P017-03 | Allocation | FIFO to earliest unpaid installment | B2 | Approved (C34) |
| D-P017-04 | Existing payments | Account for existing payments before configuring remaining installments | B2 | Approved (C34) |
| D-P017-05 | Schedule history | Preserve previous versions; mandatory revision reason | B2 | Approved (C34) |
| D-P017-06 | Past due dates | Allow with mandatory reason + audit | B2 | Approved (C34) |
| D-P017-07 | Same-date installments | Allow with deterministic ordering | B2 | Approved (C34) |
| D-P017-08 | Reconciliation / disputed overdue | Show reconciliation separately; exclude disputed amounts from confirmed overdue KPIs | B2/B4 | Approved (C34) |
| D-P017-09 | Follow-up cardinality | One active follow-up per admission + unlimited interactions | B3 | Approved (C34) |
| D-P017-10 | Assign/reassign | Director, Admin, Manager | B3 | Approved (C34) |
| D-P017-11 | Outcome fields | Remarks always; next date for open; promised date for Promised to Pay; closure reason for Closed | B3 | Approved (C34) |
| D-P017-12 | Reopened outstanding | Flag for management review; preserve closed follow-up history | B3 | Approved (C34) |
| D-P017-13 | Manual close with outstanding | Director/Admin/Manager approval + reason; outstanding unchanged | B3 | Approved (C34) |
| D-P017-14 | Follow-up performers (FD-05) | Director, Admin, Manager, Counsellor, Accountant (`FINANCE`) | B3 | Approved (C34) |
| D-P017-15 | Pending metric | Label **Pending Fee Admissions**; count admissions (no person dedupe) | B1/B4 | Approved (C34); B1 live |
| D-P017-16 | Follow-up KPI display | Active, due today, and overdue separately | B4 | Approved (C34) |
| D-P017-17 | Navigation | Dedicated **Fee Dues** sidebar | B1 | Approved (C34); B1 live |

### P017-B1 implementation notes (actual)

- Route: `/finance/fee-dues/` (`fee_dues_list`)
- Query: ACTIVE admissions with `agreed_fee − annotated POSTED paid > 0`
- Summary cards: full authorized pending-fee population (pre-filter)
- Filters: search, course, batch, payment status (Unpaid/Partially Paid), admission date range, sort allowlist, page size 10/20/50
- Exceptions: negative outstanding and cancelled-with-outstanding shown as diagnostic banner only
- No overdue classification; no schedule/follow-up models; dashboard dues KPI unchanged

### P017-B2.1 / B2.1A implementation notes (actual)

- Models: `finance.FeeSchedule`, `finance.FeeInstallment`; choices `FeeScheduleStatus`
- Migration: `apps/finance/migrations/0006_fee_schedule_foundation.py`
- Permissions helpers only (no endpoints): `can_configure_fee_schedules`, `can_resolve_fee_schedule_review` (Director/Admin/Counsellor)
- Admin: read-only diagnostic registration; no add/delete; no bulk actions; all fields readonly
- Baseline: snapshots + `baseline_last_payment` (interim Option C PK boundary); PaymentAllocation deferred to B2.3
- Review: header `review_required` metadata (not lifecycle status)
- Tests: `apps/finance/tests/test_fee_schedule_models.py` (25); full suite **384 passed** (B2.1A re-run)
- Isolated upgrade (partial/full/reversed+VOID/fee-change/batch attr) + fresh migrate + DB IntegrityError checks; Neon untouched
- No schedule UI, allocation services, or follow-up models
- **B2.2 readiness:** configuration services may draft schedules, but operational ACTIVE exposure should remain fail-closed until B2.3 allocation + reverse/fee-change reconciliation exist

### P017-B2.2 implementation notes (actual)

- Services: `apps/finance/fee_schedules.py` — `create_draft_fee_schedule`, `revise_draft_fee_schedule`, fail-closed `activate_fee_schedule`
- Lock order: Admission `select_for_update` → draft schedule/installment locks → version via `Max(version)+1` under unique constraint
- Validation: remaining balance / partial OK / excess reject; past due reason per line; `expected_outstanding` stale-form guard
- Lifecycle: draft create DRAFT; revise marks prior DRAFT → SUPERSEDED and creates next DRAFT; unexpected ACTIVE rejected
- Activation: `schedule_activation_is_ready()` False without PaymentAllocation; env cannot bypass; UI Activate disabled
- Views/URLs: configure, detail, history, activate POST (always rejected)
- UI: Fee Dues actions; admission detail schedule card; formset + `static/js/fee_schedule_form.js`
- Audit: durable schedule/installment rows + `emit_fee_schedule_audit` hook (rollback if raises); audit app still empty
- Tests: `test_fee_schedule_config.py` (**37** incl. B2.2A e2e/stale-version extras); full suite **421 passed**; browser evidence `docs/verification/p017-b2-2/`
- **No** overdue KPIs, follow-ups, or operational activation in B2.2

### P017-B2.3 / B2.3A implementation notes (actual)

- Models: `FeeScheduleBaselinePayment`, `PaymentAllocation`; choice `PaymentAllocationStatus`
- Migration: `apps/finance/migrations/0007_fee_schedule_baseline_and_payment_allocation.py` (depends on `0006`)
- Services: `apps/finance/fee_allocation.py` — baseline capture + FIFO allocate; wired into `record_payment`
- Lock order (allocation inside `record_payment`): Admission (existing outer) → Payment → FeeSchedule (ACTIVE) → Installments (`due_date, sequence, id` + `select_for_update`) → existing Allocation rows → new Allocation rows; Receipt/ReceiptSequence remain after allocation when issuance active
- DB constraints: unique baseline `(schedule, payment)`; unique allocation `(payment, installment)`; amount ≥ 0.01; ACTIVE/REVERSED reversal-metadata check
- Service invariants (not DB-only): same-admission, POSTED eligibility, baseline exclusion, payment/installment aggregate caps, current ACTIVE schedule only
- Audit: `emit_allocation_audit` mandatory hook (rollback if raises); durable rows remain source of truth
- Admin: read-only diagnostic for both new models
- Activation: `schedule_activation_is_ready()` still **False** (models exist; B2.4 reconciliation missing); env cannot bypass
- Draft vs operational baseline: draft snapshots can go stale; operational capture rejects stale ACTIVE snapshots; verification path may refresh draft snapshots without activating. Existing snapshot fields are sufficient for B2.4 if activation revalidates + captures baseline atomically — no unapproved fields added in B2.3
- Tests: `test_fee_allocation.py` (A–AH + e2e + receipt regression, **35**); B2.3A full suite **456 passed**
- Isolated upgrade `0006→0007` preserves Admission/Payment/Schedule/Installment; new tables empty (no backfill)
- **No** operational activate, allocation reversal service, fee-change reconciliation, overdue UI, follow-ups

### P017-B2.4 reconciliation architecture (proposed — not implemented)

| Topic | Recommended behavior for approval |
| --- | --- |
| Reverse baseline payment | Mark schedule `review_required`; exclude REVERSED from valid paid; keep baseline identity row; do **not** auto-reshuffle later FIFO rows |
| Reverse allocated payment | **Option A (recommended):** reverse only that payment’s allocation rows (ACTIVE→REVERSED with actor/time/reason); preserve subsequent valid allocations; flag schedule review; do **not** silently redistribute |
| Option B redistribute | Rebuild FIFO attribution with new event identity; current unique `(payment, installment)` blocks a second ACTIVE row for the same pair after REVERSED — would need approved uniqueness/event redesign before implementation |
| Partial allocated + unscheduled reverse | Reverse only that payment’s ACTIVE allocations; admission outstanding recalculates from POSTED payments; unscheduled remainder is derived — flag review |
| Reverse after full settlement / later payments | Same as Option A; do not rewrite later payments’ attributions |
| Fee increase/decrease / direct fee change | Recompute outstanding; if scheduled remaining ≠ outstanding → `review_required` + discrepancy metadata; no auto rewrite of installments |
| Review-required payment handling | **Recommend:** collect payment (do not block money); leave temporarily **unattributed** (skip FIFO) until review resolved — already the B2.3 interim behavior; do not invent overdue from disputed schedule amounts |
| Payments while review pending | Remain valid POSTED collections reducing outstanding; no confirmed installment attribution / overdue badges until review cleared |
| Revision activation | Capture new baseline of all current POSTED payments; supersede prior ACTIVE; do not copy historical allocations |
| Final operational baseline capture | Atomic with DRAFT→ACTIVE / prior ACTIVE→SUPERSEDED; revalidate snapshots; fail closed on stale draft |
| Confirmed overdue exclusion | Disputed / review-required amounts excluded from confirmed overdue KPIs (D-P017-08) |
| Lock order | Admission → FeeChangeRequest (if any) → Payment → Receipt (void) → FeeSchedule → Installments → Allocations |

### Deferred service-level invariants (not DB-enforced alone)

- Atomic operational activate: DRAFT→ACTIVE while prior ACTIVE→SUPERSEDED (blocked until B2.4)
- Review flagging on fee-change / reverse; exclude disputed overdue from KPIs
- save() does not auto-call full_clean(); services call validation
- B19/P021: raw SQL / QuerySet.update can still mutate rows
- Durable idempotency key field for schedule POST (not added; PRG + unique version + single-draft rule)
- PostgreSQL concurrency of allocation locks not proven by SQLite tests

---

## 28. P017-B2.5 / B2.5A implementation notes (C39 / OD01–OD22)

- **Paid / remaining / status:** sum of ACTIVE allocations to POSTED payments on the applicable schedule version; remaining = amount − paid; Unpaid / Partially Paid / Fully Paid — all dynamic (no mutable installment balance/status columns).
- **Business date:** Asia/Kolkata; no grace; overdue days from approved due date; aging 1–7 / 8–15 / 16–30 / 31–60 / 61+.
- **Confirmed vs review:** DRAFT/HISTORICAL/review-required schedules contribute no confirmed overdue/due-today/upcoming; review-required outstanding reported separately; zero-outstanding unresolved reviews remain visible.
- **Fee Dues:** preserve Total Agreed / Valid Paid / Outstanding / Pending Fee Admissions; add confirmed overdue, due today, upcoming, unscheduled, review-required outstanding, unresolved review count; due-category filters; overdue sort by oldest unpaid confirmed overdue due date.
- **Stale drafts:** `draft_basis_max_payment_id` (any-status), `draft_basis_max_fee_change_request_id`, `draft_basis_max_review_event_id`; NULL FCR/review watermarks fail closed after `0009` upgrade.
- **Evidence:** `docs/verification/p017-b2-5/` (A–CO matrix, six-event E2E, portfolio A–E, fresh/upgrade `0009`, seven-width CM).
- **Not in B2.5:** operational ACTIVE activation, fee follow-ups, dashboard dues KPIs.

## 29. Remaining production dependencies (unchanged)

External MOT register; physical book cutover; live ENABLED; PostgreSQL concurrency; B19/P021; statutory CIN/office; financial UAT; production deploy.
**Do not** change receipt activation settings in P017.

---

## 30. Out of scope for R1 (deferred)

Automated SMS/WhatsApp/email, Celery/Redis, public payment portals, refunds, partial payment reverse, student master entity, profit KPIs (B10).
