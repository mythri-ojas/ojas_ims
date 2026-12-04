# Fee Follow-up Management Specification (P017-B3)

**Tasks:** OjasIMS-R1-P017-B3.1 (database foundation) · **P017-B3.2** (operations) · **P017-B3.3** (interactions & promises) · **P017-B3.4** (closure & reopen)
**Status:** **B3.1–B3.4A ACCEPTED** (`0010`–`0013`, C41–C44). Closure/automatic settlement/reopen complete for R1 development. Workspace tabs remain **B3.5**.
**Branch context:** Parent B3.3A `d783f03`; B3.4A evidence 4 December 2026 (`docs/verification/p017-b3-4/`).

---

## 1. Decisions FU01–FU12 (C41)

| ID | Decision |
| --- | --- |
| FU01 | Manual creation by authorized staff |
| FU02 | Mandatory initial staff assignment |
| FU03 | All authorized staff can view; assigned staff and management can update; assignment/reassignment by Director/Admin/Manager |
| FU04 | High / Medium / Low priority, manually selected |
| FU05 | Phone, WhatsApp, Email, In Person, Other contact methods |
| FU06 | Optional promised amount with mandatory promised date for Promised to Pay |
| FU07 | Dynamically display Promise Missed; preserve interaction history (no mutable flag; B3.3) |
| FU08 | Staff submits closure request; management approves or rejects |
| FU09 | Outstanding reopened after reversal/fee increase → management review; new follow-up created manually |
| FU10 | Follow-up number `FUP-YYYY-####` (Asia/Kolkata year; annual org-wide; immutable) |
| FU11 | Overdue / Due Today / Upcoming / Closed date classification (dynamic; B3.5) |
| FU12 | Navigation within Fee Dues workspace using tabs (B3.5) |

Previously approved P017-A follow-up requirements (one active per admission, unlimited history, mandatory remarks, management manual closure approval, automatic closure when outstanding = 0, preserve closed history) remain in force.

---

## 2. Selected architecture (B3.1)

| Model | Purpose |
| --- | --- |
| `FeeFollowUp` | Main OPEN/CLOSED task; mandatory owner; priority; next date; closure metadata |
| `FeeFollowUpInteraction` | Append-oriented communication history |
| `FeeFollowUpAssignmentHistory` | Initial + reassignment evidence |
| `FeeFollowUpClosureRequest` | PENDING/APPROVED/REJECTED closure requests (save does not close) |
| `FeeFollowUpReopenReview` | Management review when settled outstanding reopens (≠ schedule review) |
| `FeeFollowUpSequence` | Annual `year` + `next_value` for FUP numbering (allocated in B3.2) |
| `FeeFollowUpChangeEvent` | Append-only priority / next-date / past-date-on-create evidence (B3.2 / FC03) |
| `FeeFollowUpPaymentPromise` | CURRENT / REPLACED / CANCELLED promise lifecycle (B3.3 / FP01–FP03) |
| `FeeFollowUpPromiseBaselinePayment` | Durable pre-promise Payment identities (B3.3 / FP04) |
| `FeeFollowUpInteractionCorrection` | Append-only remarks/contact-method corrections (B3.3 / FP12) |

Enquiry follow-ups are a separate workflow and are **not** reused.

Not a financial ledger: no mutable paid/outstanding/overdue/aging/promise_missed fields. Reopen review outstanding snapshots are historical evidence only.

---

## 3. Numbering

Format `FUP-YYYY-####` aligned with ADM/PAY annual year prefix (Asia/Kolkata). Sequence model is separate from MOT `ReceiptSequence`. No allocation in B3.1 (no migration seed, no `full_clean` consumption).

---

## 4. Constraints (database)

- Unique `follow_up_number`
- At most one OPEN follow-up per admission
- OPEN lifecycle metadata vs CLOSED metadata consistency (incl. MANUAL vs AUTOMATIC actor rules)
- Interaction remarks non-empty (DB); whitespace rejected in `clean()`
- Promised date required for PROMISED_TO_PAY; positive amount when supplied
- At most one PENDING closure request per follow-up
- Closure request decision metadata consistency
- Unique `source_event_identity` on reopen reviews
- Sequence year unique; `next_value >= 1`

---

## 5. Permission foundation (helpers only; no routes)

View/create roles: Director, Admin, Manager, Counsellor, Finance (Accountant).  
Assign / decide closure / reopen manage: Director, Admin, Manager.  
Update/interact/request closure: assigned owner or management.

**B3.2 (C42):** Non-management creators self-assign; Director/Admin/Manager may select initial owner (FC01). Reassignment with mandatory reason (FC04). Inactive owner warning without auto-reassign (FC05).

---

## 6. Implemented in B3.2 / B3.2A ACCEPTED

Services in `apps/finance/fee_followups.py`: `create_fee_followup`, `reassign_fee_followup`, `update_fee_followup`, `allocate_followup_number`. Views/URLs: create, detail, update, reassign. Forms: `FeeFollowUpCreateForm`, `FeeFollowUpReassignForm`, `FeeFollowUpUpdateForm`.

## 6b. Implemented in B3.3 (C43 / FP01–FP12)

Services in `apps/finance/fee_followup_interactions.py`: `record_fee_followup_interaction`, `cancel_payment_promise`, `record_interaction_correction`, `calculate_promise_fulfillment` / `classify_payment_promise`, baseline capture. Views: record interaction, cancel promise, correct interaction. Forms: `FeeFollowUpInteractionForm`, `PaymentPromiseCancellationForm`, `FeeFollowUpInteractionCorrectionForm`. Migration `0012`. CLOSED outcome not selectable in B3.3. No outbound messaging. Dynamic fulfillment only; settlement timing may be unavailable without a financial event ledger.

### FP01–FP12

| ID | Decision |
| --- | --- |
| FP01 | One CURRENT applicable promise per follow-up |
| FP02 | Replace current promise; preserve history |
| FP03 | Authorized cancellation with mandatory reason |
| FP04 | Accumulate eligible POSTED payments after durable baseline |
| FP05 | Specified amount fulfilled by eligible paid ≥ amount OR outstanding = 0 |
| FP06 | Unspecified amount fulfilled only by positive eligible payment |
| FP07 | Dynamic Promise Missed after promised date if unfulfilled |
| FP08 | Recalculate after reversal; preserve promise history |
| FP09 | Distinguish on-time vs late payment fulfillment |
| FP10 | Specified amount positive and ≤ outstanding at recording |
| FP11 | Past promised dates allowed with mandatory reason |
| FP12 | Interaction corrections append-only |

## 6c. Implemented in B3.4 (C44 / CL01–CL23 / SR01–SR04 / TC01–TC07)

Services in `apps/finance/fee_followup_lifecycle.py`: closure request/approve/reject/withdraw; automatic settlement closure; promise `ENDED_BY_FOLLOWUP_CLOSURE`; reopen create/resolve/auto-settle; `evaluate_fee_followup_financial_transition` hooked into payment, reversal, and fee-change approval. Direct admission fee gates under admission lock (SR01–SR04 / TC05). Migration `0013`. Domain rows are durable evidence; `emit_fee_followup_audit` remains log-only. No new financial event model.

### CL01–CL23 (summary)

Manual closure request (owner/management); no self-approval (CL02) or self-rejection (CL18); mandatory rejection/withdrawal reasons; pending does not freeze operations; settlement supersedes pending requests; closure financial snapshots; distinct promise end on closure; automatic close on outstanding zero with durable source + financial actor; reopen on zero→positive with source dedup; three management resolution paths with mandatory reasons (CL20); automatic review settlement; legacy CLOSED without snapshots preserved (CL22); previous CLOSED selection by `closed_at`, `id` (CL23).

## 7. Deferred

B3.5 workspace/tabs/classification. No Django signals as sole lifecycle mechanism. Operational activation and live MOT remain blocked. PostgreSQL concurrency verification remains a release blocker.

Evidence: `docs/verification/p017-b3-1/` (foundation), `docs/verification/p017-b3-2/` (operations), `docs/verification/p017-b3-3/` (interactions/promises), `docs/verification/p017-b3-4/` (closure/reopen).
