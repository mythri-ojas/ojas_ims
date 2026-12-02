# Fee Dues, Installment Scheduling and Follow-up Specification (P017)

**Tasks:** OjasIMS-R1-P017-A (architecture) · **P017-B1 / B1A (outstanding listing) ACCEPTED**  
**Status:** Architecture **COMPLETE** (C33 + **C34**). P017-B1 workspace accepted. Schedules/follow-ups/dashboard KPIs remain B2–B4.  
**Branch context:** `feature_1` after P017-B1A checkpoint (parent `bb39a73` / P016-B4A).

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

Eleven business requirements (**FD-01…FD-11**) are confirmed as **C33**. Additional architecture decisions (**D-P017-01…17**) are confirmed as **C34**. P017-B1 implements outstanding listing only.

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

## 7. Fee schedule architecture (proposed)

### 7.1 Structure recommendation

**FeeSchedule (header) + FeeInstallment (lines)** — minimum maintainable history.

Rationale: revision/supersede needs a header version; lines need ordered amounts/dates; review metadata fits the header.

### 7.2 Proposed `FeeSchedule` fields (proposed)

| Field | Type | Notes |
| --- | --- | --- |
| id | PK | |
| admission | FK PROTECT | |
| status | Char | DRAFT / ACTIVE / SUPERSEDED / CANCELLED / REVIEW_REQUIRED |
| version | PositiveInt | Monotonic per admission |
| supersedes | FK null | Prior schedule |
| total_scheduled_amount | Decimal | Sum of lines at save |
| review_reason | Text blank | |
| review_flagged_at | DateTime null | |
| review_resolved_by / at | FK / DateTime | |
| resolution_remarks | Text blank | |
| created_by / updated_by | FK PROTECT/SET_NULL | |
| created_at / updated_at | | |
| remarks | Text blank | |

### 7.3 Proposed `FeeInstallment` fields (proposed)

| Field | Type | Notes |
| --- | --- | --- |
| id | PK | |
| schedule | FK CASCADE or PROTECT | Prefer PROTECT if allocations exist |
| sequence | PositiveInt | Order within schedule |
| installment_number | Char blank | Display id e.g. INST-1 |
| amount | Decimal ≥ 0.01 | Original commitment |
| due_date | Date | Manual only |
| remarks | Text blank | |

**No** stored “paid_amount” on installment without allocation model — derive from allocations (§15).

### 7.4 Lifecycle (stored vs calculated)

**Stored (schedule):** Draft → Active → (Review Required) → Active or Superseded / Cancelled.

**Calculated (installment, never sole status field):** Upcoming | Due Today | Overdue | Partially Paid | Paid — and combinations (e.g. Partially Paid + Overdue).

---

## 8. Scheduling approach comparison

| | **Option A — Schedule entire agreed fee** | **Option B — Schedule remaining outstanding** |
| --- | --- | --- |
| Initial payments | Must allocate prior POSTED into installments | Natural: schedule only remainder |
| Historical admissions | Needs back-allocation story | Simpler: schedule what remains |
| Fee change / reverse | Discrepancy vs full fee common | Discrepancy vs remainder still possible |
| Complexity | Higher | Lower |

**Recommendation (not approved):** **Option B** — schedule the **remaining outstanding** at schedule activation time; permit **partial scheduling** so unscheduled balance can exist (**D-P017-01/02** must confirm).

Do **not** auto-derive due dates from admission/batch/course dates (FD-01).

### Open validation policies (do not invent)

- Past due dates allowed? (**D-P017-06**)
- Multiple installments same date? (**D-P017-07**)
- Reschedule reason mandatory? (**D-P017-05**)

---

## 9. Payment allocation

### 9.1 Policy options

| Option | Description |
| --- | --- |
| A | Earliest due date first (tie-break: sequence, then id) |
| B | Manual installment selection only |
| C | Earliest-due-first default + approved manual override |

**Recommendation (not approved):** **Option C** with default **A** behavior; manual override restricted to payment-collect roles (**D-P017-03**).

### 9.2 Worked example (earliest-due-first)

Agreed 15000; paid 5000; outstanding 10000.  
Schedule: 4000 (15 Dec), 3000 (30 Dec), 3000 (15 Jan).  
Pay +2000 → Inst1 remaining **2000**; Inst2 **3000**; Inst3 **3000**; valid paid **7000**; outstanding **8000**.  
On 20 Dec: overdue **2000**; due today **0**; upcoming **6000**.

### 9.3 Persisted `PaymentAllocation` (recommended)

| Field | Notes |
| --- | --- |
| payment | FK PROTECT |
| installment | FK PROTECT |
| amount | Decimal > 0 |
| allocated_at | server |
| status | ACTIVE / REVERSED |
| reversed_at / reason | when payment reversed |
| schedule_version | int |
| created_by | optional collector |

**Constraints:** Σ ACTIVE allocations per payment ≤ payment.amount; per installment ≤ installment.amount; payment.admission = installment.schedule.admission; no ACTIVE allocation on REVERSED payment.

Allocation rows **never** increase dashboard collections.

Pre-schedule payments: remain unallocated until schedule exists; then backfill by approved policy (**D-P017-04**) or leave unscheduled coverage only.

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

Prefer **header fields + immutable prior versions** over silent in-place amount edits. Optional `FeeScheduleReviewEvent` if audit density requires it (future).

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

## 18. Entity relationship (proposed)

```
Admission 1—* Payment 1—0..1 Receipt
Admission 1—* FeeChangeRequest
Admission 1—* FeeSchedule 1—* FeeInstallment
Payment 1—* PaymentAllocation *—1 FeeInstallment
Admission 0..1 active FeeFollowUp 1—* FeeFollowUpInteraction
User ← FKs (created_by, assigned_to, resolved_by, …)
```

All new entities **proposed**. Deletion: PROTECT admissions/payments; no user delete of history via ordinary UI.

**Indexes (proposed):** `(admission, status)` on schedule/follow-up; `(due_date)` on installment; `(assigned_to, follow_up_due_at)`; `(payment, status)` on allocation.

---

## 19. Migration strategy (future additive)

- No historical due dates fabricated.
- Existing admissions appear in outstanding list **without** schedule (scenario A/AB).
- Schedules created only by authorized staff after go-live of B2.
- Preserve all Payment/Receipt/FeeChangeRequest rows.
- No edits to applied migrations.

---

## 20. Transaction / lock ordering

Preserve admission-first financial locks:

1. Admission  
2. Payment (collect/reverse)  
3. Receipt (issue/void)  
4. FeeSchedule / Installment / Allocation (new)  
5. FeeFollowUp (closure in same TX when outstanding hits zero)

Avoid locking ReceiptSequence on reverse/void (existing).  
PostgreSQL concurrency still **unverified** (production gate).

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
| **P017-B2** | Schedule models, manual dues, allocation policy (once approved), due calculations, review flags, history |
| **P017-B3** | Fee follow-up models, workspace, outcomes, auto-close, reopened-balance policy (once approved) |
| **P017-B4** | Dashboard metrics + action centre + reconciliation |
| **P017-B4A** | End-to-end acceptance + checkpoint |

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

---

## 28. Remaining production dependencies (unchanged)

External MOT register; physical book cutover; live ENABLED; PostgreSQL concurrency; B19/P021; statutory CIN/office; financial UAT; production deploy.  
**Do not** change receipt activation settings in P017.

---

## 29. Out of scope for R1 (deferred)

Automated SMS/WhatsApp/email, Celery/Redis, public payment portals, refunds, partial payment reverse, student master entity, profit KPIs (B10).
