# Expense Implementation Plan (P018)

**Status:** **P018-BA COMPLETE (C67)** — consolidated development acceptance A→B7A. Schema `finance.0018`. Production deployment **NOT AUTHORIZED**. **P019-A COMPLETE (C68)** architecture only; **P019-B1 not started.** D-P018-13 deferred. Advances/refunds/recovery deferred. Durable object storage remains production blocker.
**Parent:** `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md`

---

## 1. Phase overview

| Phase | Objective | Schema? | Stop until authorized |
| --- | --- | --- | --- |
| **P018-A** | Architecture & business specification | No | Complete when docs accepted |
| **P018-B0** *(proposed foundation if needed)* | Minimal Centre master / scope helpers | Yes | Only if D-P018-05 requires it before B1 |
| **P018-B1** | Expense Category Master | Yes | Explicit auth |
| **P018-B2** | Expense creation + supporting documents | Yes | **ACCEPTED (C56)** |
| **P018-B3** | Approval & rejection | Yes | **ACCEPTED (C58)** |
| **P018-B4** | Payments & reversal | Yes | **ACCEPTED (C60)** |
| **P018-B5** | Recurring tracking | Yes | **ACCEPTED (C62)** |
| **P018-B6** | Register, search, filters, reports | Yes (read-only) | **ACCEPTED (C64)** |
| **P018-B7** | Expense dashboard integration | Yes (read-only) | **ACCEPTED (C66)** |
| **P018-BA** | Consolidated acceptance + Git checkpoint | No | After B7 |

Do **not** silently add phases beyond B0 foundation when centre/retrospective architecture blocks B1. B0 is conditional and requires explicit approval.

---

## 2. Phase detail

### P018-A — Architecture (this task)

- **Objective:** Repository-grounded spec; EX01–EX22; open register; ARC matrix.
- **Scope:** Documentation only.
- **Dependencies:** P017-B4A complete (verified).
- **Schema:** None.
- **Stop:** No B1 code; no commit required.

### P018-B0 / P018-CF — Centre foundation (required before B2)

- **P018-CF-A (docs / C52):** architecture complete — awaiting acceptance and D-CF approvals.
- **Objective:** Durable Centre + membership/scope helpers for EX18.
- **Dependencies:** D-P018-05 resolved interim (C50); D-CF-01…32 for implementation detail.
- **Schema:** Centre (+ UserCentreMembership) — **not created yet**.
- **Phased plan:** CF-B1 Centre Master → CF-B2 Membership → CF-B3 Scope → CF-BA acceptance.
- **Acceptance:** Scope helpers unit-tested; branding label unchanged as security boundary.
- See `docs/CENTRE_FOUNDATION_IMPLEMENTATION_PLAN.md`.

### P018-B1 — Expense Category Master — **IMPLEMENTED (C50)**

- **Objective:** Dynamic categories EX01 — **done**.
- **Schema:** `ExpenseCategory` + `finance.0014` (no seeds).
- **Permissions:** Director/Admin manage; Manager/Accountant view.
- **Stop:** No Expense model; centre foundation required before B2.
- Evidence: `docs/verification/p018-b1/`.

### P018-B2 — Creation & documents — **ACCEPTED (P018-B2A / C56)**

- **Objective:** Expense create/edit draft; submit → `PENDING_APPROVAL`; `EXP` on submit; attachments; vendor/GST optional; backdate reason; EX07 claim metadata (no `ExpensePayment`).
- **Dependencies:** B1 + Centre Foundation (complete).
- **Schema:** `Expense`, `ExpenseSequence`, `ExpenseAttachment` — migration `finance.0015_expense_creation_foundation`.
- **Acceptance:** `docs/verification/p018-b2a/` — matrix **150/150**; E2E A–L; suite **776**; browser **70/0** overflow.
- **Decisions:** C55 + C56 (see `DECISION_LOG.md` — preserve C55 ID meanings).
- **Stop observed:** No approve/pay routes; no `ExpensePayment`.

### P018-B3 — Approval & rejection — **ACCEPTED (P018-B3A / C58)**

- **Objective:** Lifecycle EX04–EX06; withdraw/reopen/cancel unpaid approved; append-only history — **done**.
- **Schema:** `finance.0016_expense_approval_foundation` — `ExpenseApprovalHistory`; denorm approval fields; `submission_version`.
- **Decisions:** C57 (D-P018-10…12, 14; D-P018-13 deferred).
- **Acceptance:** `docs/verification/p018-b3a/` — matrix **160/160**; E2E A–N; suite **794**; browser **84/0**.
- **Stop observed:** No `ExpensePayment`.

### P018-B4 — Payments & reversal — **ACCEPTED (P018-B4A / C60)**

- **Objective:** EX08–EX10, EX16, EX07 retrospective; separate payment dimension — **done**.
- **Dependencies:** B3 (approved expenses).
- **Schema:** `finance.0017_expense_payment_foundation` — `ExpensePaymentSequence`, `ExpensePayment`; optional `ExpenseAttachment.expense_payment` FK.
- **Services:** `apps/finance/expense_payments.py` — record payment; Director full reverse; outstanding calc; idempotency.
- **Decisions:** C59 (D-P018-07, 15–18, 22–23, 26; advances deferred).
- **Acceptance:** `docs/verification/p018-b4a/` — matrix **200/200**; suite **814**; browser **112/0**.
- **Stop observed:** No B5 recurring; no exports (EX22).

### P018-B5 — Recurring — **ACCEPTED (P018-B5A / C62)**

- **Objective:** EX13 manual tracking — **done**.
- **Dependencies:** B4 complete.
- **Schema:** `finance.0018` — `RecurringExpenseSequence`, `RecurringExpense`, `RecurringExpenseOccurrence`, `RecurringExpenseChangeHistory`.
- **Services:** `recurring_expenses.py`, `recurring_schedule.py`; manual generate → DRAFT Expense; skip/pause/resume; REC numbering.
- **Decisions:** C61 (RE01–RE25); C62 acceptance.
- **Acceptance:** `docs/verification/p018-b5a/` — matrix **287/287**; E2E A–O; suite **835**; browser **98/0**.
- **Stop observed:** No B7 dashboard; no scheduler; exports deferred.

### P018-B6 — Register / search / reports — **ACCEPTED (P018-B6A / C64)**

- **Objective:** Workspace EX21; EX17 reporting definitions.
- **Dependencies:** B4/B5.
- **Schema:** No new migration (read-only on `finance.0018`).
- **Services:** `expense_reports.py`, `expense_report_periods.py`; advanced register filters; Reports workspace.
- **Decisions:** C63 (ER01–ER30); C64 acceptance.
- **Acceptance:** `docs/verification/p018-b6a/` — matrix **230/230**; E2E A–T; suite **845**; browser **112/0**.
- **Stop observed:** No CSV/Excel/PDF; no B7 dashboard; no historical as-of payable reconstruction.

### P018-B7 — Dashboard integration — **ACCEPTED (P018-B7A / C66)**

- **Objective:** Expense KPIs on Operations dashboard; P020-ready helpers.
- **Dependencies:** B6; P017-B4A ORM lessons.
- **Schema:** No new migration.
- **Services:** `apps/finance/expense_dashboard.py` merged via `apps/core/dashboard.py`.
- **Decisions:** C65 (DE01–DE25); C66 acceptance.
- **Acceptance:** `docs/verification/p018-b7a/` — matrix **220/220**; E2E A–T; browser **112/0**.
- **Stop observed:** No P018-BA; no P019; no P&L; no exports.

### P018-BA — Consolidated acceptance

- **Objective:** Full ARC/E2E A–J; regression; browser seven widths; Git checkpoint.
- **Dependencies:** B1–B7 accepted.
- **Production:** Still not live-ready without storage/centre/UAT/PostgreSQL concurrency as applicable.

---

## 3. Future testing matrix (not executed in A)

Categories; activate/deactivate; EXP numbering; create; required fields; centre scope; self-approval; transitions; rejection history; retrospective proof; employee-funded classification; partial/overpay/duplicate pay; reverse; backdate; tax arithmetic; attachment security; recurring dupe; report accuracy; permission isolation; GET immutability; atomic rollback; PostgreSQL concurrency plan; ORM; responsive browser.

### Mandatory future E2E scenarios

| ID | Scenario | Expect |
| --- | --- | --- |
| A | Expense ₹10,000; other user approves; no pay | Approved payable ₹10,000 |
| B | Approved ₹34,300; pay ₹20k + ₹5k | Valid paid ₹25,000; outstanding ₹9,300 |
| C | Reverse second ₹5,000 | Valid paid ₹20,000; outstanding ₹14,300 |
| D | Pay remaining | Outstanding 0 |
| E | Creator approves | Rejected; no mutation |
| F | Org already-paid + proof; pending approval | Cash movement distinct from approved obligation |
| G | Employee-funded | Org outflow 0 until reimbursement |
| H | Cross-centre IDOR | Denied |
| I | Duplicate recurring period | Handled per rules |
| J | Cross-period reverse | History + correction reporting |

---

## 4. Open business decision register

Recommendations are **not approved**.

| ID | Question | Options | Recommended | Rationale | Financial | Security | Schema | Depends |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-P018-01 | Application placement | A finance / B expenses app | **RESOLVED (C50): A finance** | Baseline P13; shared services | Low | Same if models distinct | Models in finance | B1 done |
| D-P018-02 | Category manage roles | Dir+Admin / +Manager / +Finance | **RESOLVED (C50): Dir+Admin manage; Manager/Finance view** | Matches approve sensitivity | Low | Limits master tampering | None | B1 done |
| D-P018-03 | Category uniqueness | Org-wide / per centre | **RESOLVED (C50): Org-wide CI unique name** | Gap today | Low | — | Unique constraint | B1 done |
| D-P018-04 | Initial category seeds | None / proposed 14 | **RESOLVED (C50): No production seeds** | Avoid silent CapEx mix | Med | — | None | B1 done |
| D-P018-05 | Centre infrastructure | Branding-only single / minimal Centre / other | **RESOLVED interim (C50): org-wide categories now; Centre Foundation before B2** | EX18 needs durable FK for expenses | High | Critical for scope | New models later | before B2 |
| D-P018-06 | EXP allocate timing | Draft create / submit | **On submit** | Avoid burned numbers | Med | — | Nullable number on draft | B2 |
| D-P018-07 | Expense payment public number | EXPPAY / internal only / other | **EXPPAY-YYYY-####** | Parallel to PAY without reuse | Med | Traceability | Sequence | B4 |
| D-P018-08 | Draft editing | Creator only / role set | **Creator + Dir/Admin scoped** | Operational fixups | Low | Scope | — | B2 |
| D-P018-09 | Submission permissions | Same as create | **Same as create** | EX03 set | Low | — | — | B2 |
| D-P018-10 | Withdrawal | Allow pending withdraw | **Allow by submitter/creator before decision** | UX | Low | Audit event | History | B3 |
| D-P018-11 | Reject + resubmit | New expense / reopen draft | **Reopen to DRAFT with history** | Preserve number if allocated | Med | History | Status | B3 |
| D-P018-12 | Cancellation | No cancel / Dir+Admin cancel unpaid | **Dir+Admin cancel unpaid only** | Avoid silent deletes | Med | — | Status | B3 |
| D-P018-13 | Approved amendment | Lock / reapprove / cancel-recreate / request | **Audited amendment + reapprove for money fields** | FeeChange pattern | High | Audit | ChangeHistory | post-B3 |
| D-P018-14 | Extra self-approve conflicts | Creator only / +submitter/incurred | **Creator + submitter + incurred_by** | Stronger EX06 | Med | High | Fields | B3 |
| D-P018-15 | Retrospective org-paid R1 | Required path | **In scope EX07** | Approved | High | Proof | funding + payment | B2/B4 |
| D-P018-16 | Employee reimbursement | Defer / R1 settlement entity | **Design now; implement after approve** | Different cash meaning | High | High | Optional models | separate |
| D-P018-17 | Cash advance | Defer / track | **Defer** | Complexity | High | — | — | later |
| D-P018-18 | Rejected already-paid | Erase / retain + reconcile flag | **Retain outflow; reconcile flag** | Truthful cash | High | Audit | Flag/report | B4 |
| D-P018-19 | Attachment types/limits | PDF/JPEG/PNG ≤5MB etc. | **PDF/JPEG/PNG/WebP ≤5MB; max 10/expense** | Practical | Low | Malware surface | Validation | B2 |
| D-P018-20 | Storage architecture | Local MEDIA / S3-compatible | **Object storage for production; local for test** | Render disk ephemeral | High | Access control | Settings | B2 |
| D-P018-21 | Document retention | Forever / policy years | **Retain with expense forever in R1** | Financial evidence | Med | Privacy | — | B2 |
| D-P018-22 | Non-cash references | Required / optional | **Required** | Matches fee payments | Med | Fraud | Constraint | B4 |
| D-P018-23 | Full vs partial reverse | Full only / partial | **Full only R1** | Matches C30 fees | Med | Simpler | Status | B4 |
| D-P018-24 | Vendor refunds | Separate inflow / note only | **Separate future inflow type** | Don’t overload reverse | High | — | Later | later |
| D-P018-25 | Backdating limits | Unlimited / N days / period lock | **Role-gated + reason; soft 90-day warn** | EX15 without period lock | Med | Audit | — | B2 |
| D-P018-26 | Future dates | Ban / allow | **Ban payment_date > today; expense_date ≤ today+7 warn** | Control | Med | — | Validation | B2/B4 |
| D-P018-27 | Recurring frequencies | Monthly/Quarterly/Annual/Custom | **Monthly/Quarterly/Annual + custom days** | Covers rent/subs | Low | — | Enum | B5 |
| D-P018-28 | Occurrence uniqueness | Soft warn / hard unique | **Hard unique recurring+period** | Scenario I | Med | — | Constraint | B5 |
| D-P018-29 | Missed periods | Skip / require ack | **Explicit SKIP acknowledgement** | Audit | Low | — | Status | B5 |
| D-P018-30 | View expenses roles | Creators + approvers / +Counsellor | **Create+approve+pay roles only** | Confidential | Med | High | Perms | B2 |
| D-P018-31 | Org-wide reports | Dir+Admin only | **Dir+Admin** | Multi-centre | Med | High | — | B6 |
| D-P018-32 | CapEx classification | Flag / separate module | **Optional is_capital flag; no depreciation** | Avoid false OpEx | Med | — | Field | B1/B2 |

---

## 5. Checkpoint summary

**B1–B7** accepted through **C66**. **P018-BA** complete (**C67**). **P019-A** complete (**C68**). **Next:** P019-B1 — not started.

**Production:** local private attachment storage in dev/test only; **durable object storage** still required before operational go-live (C55 D-P018-20).
