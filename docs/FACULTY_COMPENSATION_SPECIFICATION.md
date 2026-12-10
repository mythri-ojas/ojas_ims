# Faculty Compensation Specification (P019-A)

**Task:** OjasIMS-R1-P019-A  
**Status:** Architecture **COMPLETE (C68)**. P019-B1 configuration master **ACCEPTED (C69–C70)**. Entitlements/payouts **NOT** implemented.
**Decision:** **C68** (FC01–FC22); B1 **C69–C70**.
**Parent checkpoint:** P019-A / **C68** (`0f64731`).
**Evidence:** `docs/verification/p019-a/`, `docs/verification/p019-b1/`, `docs/verification/p019-b1a/`

---

## 1. Purpose

Define authoritative business rules for faculty salary and revenue-share compensation so Release 1 can implement payouts without double-counting ordinary Expense Management (EX20) or mislabelling batch contribution as profit (B10 / C8).

This document is architecture only. No compensation models, migrations, services, views, templates, seeds, or calculations are created in P019-A.

---

## 2. Repository baseline (inspected)

| Area | Actual finding |
| --- | --- |
| Faculty Master | `apps.faculty.Faculty` (C23) — catalogue only; no salary/bank/User login |
| Batches | `apps.batches.Batch.faculty` FK `PROTECT` (C24) |
| Student collections | `finance.Payment` with `batch_at_payment` snapshot (C28) |
| Expense Management | Separate EXP/EXPPAY domain through `finance.0018` (C49–C67) |
| Centre Foundation | `core.Centre` + `UserCentreMembership` (C52–C54) |
| Prototype | `docs/reference/frontend_v2/js/revenue.js` posts Faculty Salary as an expense type with `batchAllocations`; Gain = period receipts − faculty paid (README: not net profit) |
| Permissions today | `can_view_faculty` / `can_manage_faculty`; expense create/approve/pay helpers; no faculty payout helpers |

**Prototype conflict:** Django must **not** copy Faculty Salary into `Expense` / `ExpensePayment`. P019 uses a dedicated compensation domain.

---

## 3. Confirmed business requirements (FC01–FC22)

| ID | Requirement |
| --- | --- |
| FC01 | Faculty compensation is a **separate financial domain** from ordinary Expense Management (EX20). Never post faculty obligations or payouts as `Expense` / `ExpensePayment`. |
| FC02 | Compensation agreements support **both** fixed-amount and percentage-of-attributed-collections schemes on the same agreement model (scheme discriminator). Closes open B4 scheme openness for architecture. |
| FC03 | Percentage bases use **POSTED** student `Payment` rows attributed via `batch_at_payment` (C28). `NULL` / unknown attribution is **excluded** from share bases. |
| FC04 | Operational percentage **rates** and fixed amounts are **per-agreement configuration**, not hardcoded constants and not production seeds in architecture/B1. |
| FC05 | Agreements key to `faculty.Faculty` (`PROTECT`). Optional batch and/or course scope is allowed; unscoped org/faculty agreements require explicit later decision before use. |
| FC06 | Calculated entitlement (obligation) is distinct from recorded payout (cash movement). Report both separately. |
| FC07 | Partial payouts against an approved entitlement are allowed; overpayment against remaining entitlement is blocked. |
| FC08 | Create/edit draft entitlement roles: Director, Admin, Manager, Accountant (`FINANCE`). |
| FC09 | Approve entitlement roles: Director, Admin only. Every entitlement requires approval before payout. |
| FC10 | No self-approval when actor is creator or submitter of the entitlement. |
| FC11 | Record payout roles: Director, Admin, Accountant (`FINANCE`). Modes: Cash, UPI, Bank Transfer, Card (align with existing finance modes). |
| FC12 | Non-cash payouts require a transaction reference. |
| FC13 | Director-only full payout reversal with mandatory reason; original payout number/amount/date/mode preserved; no partial reverse; no restore; reversal is not automatically a refund. |
| FC14 | Numbering: entitlement `FCE-YYYY-####`; payout `FCPAY-YYYY-####` via dedicated sequence rows (Asia/Kolkata year; min 4-digit padding; atomic allocation; no GET allocation). Preserve ADM/PAY/MOT/FUP/EXP/EXPPAY/REC series. |
| FC15 | Centre association is required on entitlement and payout rows for authorization/reporting. Reuse Centre Foundation membership helpers; do not invent a second membership system. Director global scope follows accepted CF policy. |
| FC16 | Batch contribution (optional reporting helper) = attributed POSTED collections − valid faculty payouts in period. Must be labelled **not net profit**. Ordinary expenses remain excluded until P020. |
| FC17 | Recurring Expense templates must **not** be used for faculty salary. Faculty schedules (if any) are a later P019 subphase decision. |
| FC18 | Historical faculty salary rows from the prototype/`localStorage` are **not** migrated. No fabricated historical payouts. |
| FC19 | Dedicated Faculty Compensation workspace under Finance/Faculty IA (exact sidebar placement open as D-P019-06). |
| FC20 | CSV/Excel/PDF exports deferred. |
| FC21 | Combined income / expense / faculty dashboard aggregation deferred to **P020**. P019 may expose a compensation-only register/report. |
| FC22 | Durable private object storage for payout proofs remains a **production** blocker (same class as expense attachments). Local private storage for test/dev only. |

---

## 4. Domain separation and double-count prevention

```mermaid
flowchart LR
  studentPay[Student_Payment_POSTED]
  batchSnap[batch_at_payment]
  agreement[FacultyCompensationAgreement]
  entitlement[FacultyCompensationEntitlement]
  payout[FacultyCompensationPayout]
  expense[Expense_ExpensePayment]

  studentPay --> batchSnap
  batchSnap -->|"share base only"| agreement
  agreement --> entitlement
  entitlement --> payout
  expense -.->|"never linked"| payout
```

Rules:

1. Faculty payout amounts must not appear in expense obligation or expense payment aggregates.
2. Expense reports and the Expense Overview dashboard continue to exclude faculty until an explicit P020 combined series is authorized.
3. Student `Payment` / MOT / Fee Dues definitions are unchanged by P019.
4. Percentage calculations read collections; they must not mutate student payment rows.

---

## 5. Agreement schemes

### Fixed amount

- Agreement stores a positive `Decimal` fixed amount and a settlement period (e.g. per batch, per calendar month).
- Entitlement generation creates an obligation for that fixed amount for the scoped period/batch.

### Percentage of attributed collections

- Agreement stores a positive percentage rate (precision defined in data-model proposal).
- Share base = sum of POSTED `Payment.amount` where `batch_at_payment` is in agreement scope and `payment_date` is in the entitlement period.
- Unknown (`NULL`) `batch_at_payment` excluded.
- REVERSED student payments excluded from the base.
- Entitlement amount = round/quantize rules documented in implementation (server-side only).

### Both on one faculty

A faculty may have multiple agreements over time (versioned). Overlapping active agreements for the same batch/period are **rejected** unless a later decision defines stacking.

---

## 6. Lifecycle (proposed)

| State | Meaning |
| --- | --- |
| DRAFT | Editable entitlement; no payout |
| PENDING_APPROVAL | Submitted; locked amount/base snapshot |
| APPROVED | Eligible for payout |
| REJECTED | Requires reopen/resubmit path in B-phases |
| CANCELLED | Terminal unpaid cancel by Director/Admin |
| CLOSED / FULLY_PAID | Derived from payouts (exact naming in B phases) |

Payouts never create approval. Approval never creates cash movement.

---

## 7. Attribution and batch faculty changes

- Entitlement batch scope snapshots faculty identity and batch number at calculation time.
- Changing `Batch.faculty` later does not rewrite historical entitlement snapshots.
- Student payment `batch_at_payment` remains frozen (C28 / B19 app-level). P019 does not add attribution-correction UI.

---

## 8. Security summary

See `docs/FACULTY_COMPENSATION_SECURITY_PERMISSION_MATRIX.md`.

Server-side role + Centre scope on every view. CSRF on mutations. POST-only mutations. No Counsellor payout. Faculty catalogue manage roles do **not** automatically grant payout rights.

---

## 9. Out of scope for P019 (all subphases unless separately authorized)

- Posting faculty as Expense
- P020 combined dashboard / P&L / GST filing
- Exports
- Faculty login accounts / User link
- Bank/PAN/Aadhaar master fields (may be deferred beyond R1)
- Automatic payroll scheduler
- Operational seed agreements or rates
- Production object storage configuration
- Live MOT / fee-schedule activation changes
- Neon / `.env` / push / merge / deploy

---

## 10. Open implementation decisions

Tracked as **D-P019-01…** in `docs/FACULTY_COMPENSATION_IMPLEMENTATION_PLAN.md`. Architecture recommendations are recorded for autonomous acceptance under **C68**; unresolved production/operational items remain Class B/C/D.

---

## 11. Acceptance of this document

P019-A is complete when FC01–FC22 are recorded under C68, companion data-model / security / plan docs exist, evidence pack exists, and **no** compensation schema or payout code has been introduced.
