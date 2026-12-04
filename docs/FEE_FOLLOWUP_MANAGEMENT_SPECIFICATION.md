# Fee Follow-up Management Specification (P017-B3)

**Tasks:** OjasIMS-R1-P017-B3.1 (database foundation)
**Status:** **B3.1 / B3.1A ACCEPTED** — models, constraints, permission helpers, read-only admin, migration `0010`. No operational services or UI. B3.2 not started.
**Branch context:** `feature_1` after P017-B2A `b4d51eb`; B3.1A acceptance 4 December 2026.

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
| `FeeFollowUpSequence` | Annual `year` + `next_value` foundation for FUP numbering (allocation in B3.2) |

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

**Open before B3.2:** how non-management creators satisfy FU02 without gaining assign-to-others privileges (self-assignment vs management-only selection).

---

## 6. Deferred

B3.2 creation/numbering/assignment services; B3.3 interactions/promises; B3.4 closure + auto-close + reopen hooks; B3.5 workspace/tabs/classification. No Django signals on payments. Operational activation and live MOT remain blocked.

Evidence: `docs/verification/p017-b3-1/`.
