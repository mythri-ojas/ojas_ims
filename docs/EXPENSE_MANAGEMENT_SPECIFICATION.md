# Expense Management Specification (P018-A)

**Task:** OjasIMS-R1-P018-A
**Status:** Architecture (C49). Expense Category Master accepted (C50–C51). **P018-B2/B2A accepted (C55–C56).** **P018-B3/B3A accepted (C57–C58).** **P018-B4/B4A accepted (C59–C60):** `ExpensePayment` + `ExpensePaymentSequence` (`finance.0017`); `EXPPAY-YYYY-####`; partial payments; Director-only full reverse; EX07 retrospective + EMPLOYEE_FUNDED reimbursement path; advances deferred; cancel blocked when POSTED payments (D-P018-18). Derived UNPAID/PARTIALLY_PAID/FULLY_PAID/N_A not persisted. **P018-B5/B5A accepted (C61–C62):** recurring templates + occurrences (`finance.0018`); `REC-YYYY-####`; manual generate → DRAFT Expense; skip/pause/resume; no scheduler. See `docs/RECURRING_EXPENSE_SPECIFICATION.md`. D-P018-13 amendments deferred. Durable object storage remains a production blocker (C55 D-P018-20). **P021-B5/B5A (C107–C108):** application-level private delivery, upload sniff/extension match, and confidential download headers verified; durable production storage still PENDING.
**Approved decisions:** EX01–EX22 recorded as **C49**; D-P018-01…05 via **C50**; B2 register via **C55**; B4 payment register via **C59** (do not contradict C55/C59 ID meanings).
**Evidence:** `docs/verification/p018-a/`, `docs/verification/p018-b1/`, `docs/verification/p018-b1a/`, `docs/verification/p018-b2a/`, `docs/verification/p018-b3a/`, `docs/verification/p018-b4a/`
**Related:** `EXPENSE_DATA_MODEL_PROPOSAL.md`, `EXPENSE_SECURITY_PERMISSION_MATRIX.md`, `EXPENSE_IMPLEMENTATION_PLAN.md`

This document distinguishes:

| Label | Meaning |
| --- | --- |
| **Approved** | EX01–EX22 / C49 — do not reinterpret without explicit approval |
| **Repository fact** | Verified in current Django code |
| **Proposed** | Architecture recommendation — not approved for implementation |
| **Open** | Decision register items (D-P018-*) awaiting business approval |

Do **not** treat proposed models, workflows, or UI as existing schema or features.

---

## 1. Executive summary

P018 defines operational institute **Expense Management** for Release 1 after P017 Fee Dues completion.

**Approved intent (EX01–EX22):** dynamic categories; immutable `EXP-YYYY-####` numbers; create / approve / pay / reverse with strict role and self-approval rules; optional supporting documents with mandatory missing-document reason; vendor fields on the expense; manual recurring tracking; centre association; separate reporting of approved obligations vs actual paid outflows; dedicated Expenses sidebar; CSV/Excel/PDF exports deferred.

**Architecture recommendation (Proposed):** place Expense Management inside the existing `apps.finance` application (Option A), with separate domain entities from student fee `Payment` / MOT receipts. Introduce a minimal durable **Centre** master before multi-centre scope can be enforced (gap today). Defer employee reimbursement and cash-advance ledgers unless separately approved. Prefer FUP/MOT-style sequence rows with `select_for_update` for expense numbering. Do not reuse student fee payment rows for expense outflows.

**P018-A does not create models, migrations, routes, templates, or seed data.**

---

## 2. P017-B4A checkpoint (mandatory gate)

Verified before documentation changes:

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `b230f9d7933ae0593890e0e8494c03d07d968bbe` |
| Message | `feat(dashboard): complete fee dues integration and finalize P017 acceptance` |
| P017-B4A commit | same as HEAD (`b230f9d…`) |
| Working tree at checkpoint | Clean |
| Ahead/behind `origin/feature_1` | `0 0` |
| Final regression | **690 passed** |
| Original 118 acceptance | PASS (evidence `docs/verification/p017-b4a/`) |
| Additional 25 performance | PASS (OPT01–OPT25) |
| Integrated E2E | PASS |
| Browser | 56 combinations / 0 overflow |
| Production safety | Receipt issuance/MOT cutover remain blocked; schedule activation fail-closed |

### ORM post-optimization (B4A)

| N admissions | Dashboard queries (after) |
| --- | --- |
| 0 | 22 |
| 10 | **25** |
| 100 | **25** |
| 500 | **25** |
| 1000 | **25** |

Pre-fix growth (~5 queries/admission: 73 / 523 / 2523) eliminated. Mandatory uncontrolled per-admission growth gate **satisfied**.

---

## 3. Approved business decisions (EX01–EX22)

Recorded exactly; mapped to **C49**.

| ID | Decision |
| --- | --- |
| EX01 | Dynamic Expense Category Master. |
| EX02 | Expense numbering `EXP-YYYY-####`. |
| EX03 | Director, Admin, Manager and Accountant may create expenses, subject to existing permission and record-scope enforcement. |
| EX04 | Director and Admin may approve expenses. |
| EX05 | Every expense requires approval. |
| EX06 | Self-approval is prohibited. |
| EX07 | Already-paid expenses may be recorded with proof and subsequent approval. |
| EX08 | Director, Admin and Accountant may record expense payments. |
| EX09 | Payment modes are Cash, UPI, Bank Transfer and Card. |
| EX10 | Multiple partial payments against an approved expense are permitted. |
| EX11 | Supporting bills and invoices are optional uploads, with mandatory reason when unavailable. |
| EX12 | Vendor name and optional vendor contact are maintained on the expense record. |
| EX13 | Recurring expenses are manually tracked with due dates. |
| EX14 | Expense date and actual payment date are separate. |
| EX15 | Authorized backdated entry is permitted with mandatory reason. |
| EX16 | Incorrect expense payments may be reversed only by Director, with mandatory reason and preserved history. |
| EX17 | Approved expense obligations and actual paid expenses must be reported separately. |
| EX18 | Expenses must be associated with an authorized centre or location. |
| EX19 | Optional supplier GSTIN, invoice number and tax breakdown; no GST filing. |
| EX20 | Faculty compensation remains under P019 and must not be double-counted. |
| EX21 | Dedicated Expenses sidebar menu. |
| EX22 | CSV, Excel and PDF exports are deferred. |

**Role mapping (repository fact):** “Accountant” in EX03/EX08 maps to existing `User.Role.FINANCE` (same as C26 payment collection). Do not invent a new role label without B15 approval.

**Additional requirements:** None beyond EX01–EX22 and open decisions in §23 / implementation plan.

---

## 4. Scope

### In scope (P018)

- Operational expense categories (dynamic master)
- Expense recording and register
- Vendor details on the expense (no Vendor Master)
- Expense obligations and approval/rejection
- Already-paid expense reporting with proof
- Full and partial organization-funded payments
- Director-only payment reversal
- Manual recurring expense tracking and due dates
- Search, filters, category-wise and centre-wise reporting
- Expense dashboard integration (P018-B7 / future P020 contract)

### Explicit exclusions

| Exclusion | Notes |
| --- | --- |
| Employee payroll | Out of R1 expense scope |
| Faculty compensation calculations | **P019** only (EX20) |
| GST return filing | EX19 recording only |
| Automated bank / UPI execution | System records events; does not transfer funds |
| Full GL / depreciation / inventory / PO procurement | Out of scope |
| Vendor Master | EX12 on-record fields only |
| CSV / Excel / PDF exports | EX22 deferred |
| Automated recurring expense generation | EX13 manual only; no background jobs |

---

## 5. Existing repository assessment

### Installed apps (fact)

`accounts`, `core`, `courses`, `faculty`, `batches`, `enquiries`, `admissions`, `finance`, `certificates`, `reports`, `audit` (+ Django contrib). **No `apps.expenses`.** `audit` / `certificates` / `reports` remain stubs.

### Roles (fact)

ADMIN, MANAGER, FINANCE, COUNSELLOR, COORDINATOR, DIRECTOR, RECEPTIONIST.

### Permissions (fact)

`common/permissions.py` has finance collect/view/reverse, fee-change, fee-dues, follow-up helpers. **No centre/location scope helpers.**

### Centre / location (fact — EX18 gap)

- **No** Centre / Location / Branch / Campus model.
- `common.branding.centre_label = "Anantapuramu"` is branding only.
- Sidebar geo label is not a security boundary.
- `Receipt.centre_name_snapshot` copies branding string at MOT issuance.

### Finance reuse (fact)

| Asset | Reuse for P018 |
| --- | --- |
| `Payment` / MOT / allocations | **Do not reuse** for expense outflows |
| `FeeChangeRequest` | Pattern for approval + durable request (not direct reuse) |
| Follow-up append-only history | Pattern for approval / change events |
| `FeeFollowUpSequence` + `select_for_update` | Preferred numbering pattern for EXP |
| `allocate_payment_number` Max()+retry | Avoid for EXP; prefer counter row |
| `reverse_payment` | Pattern for Director-only full reverse |
| `quantize_money` / Decimal | Reuse money discipline |
| `emit_*_audit` log helpers | Log-only — **not** durable transactional audit (B19) |
| FileField / attachments | **None** — net-new |
| MEDIA FileSystemStorage | Ephemeral on Render — storage decision open |

### Dashboard (fact)

`build_dashboard_context` + `dashboard_fee_dues` reuse authoritative helpers. Expense KPIs must follow the same pattern (no duplicate money engine). Apply P017-B4A ORM lessons.

---

## 6. Application placement

| Option | Summary |
| --- | --- |
| **A — `apps.finance`** | Expenses live beside payments/receipts; matches `ARCHITECTURE_BASELINE` / P13 |
| **B — dedicated `apps.expenses`** | Stronger domain separation; new app registration, URL namespace, migration ownership |

**Recommendation (Proposed): Option A — Expense Management within `apps.finance`.**

Justification:

- Consistency with baseline proposal (expenses, payments, receipts, faculty payouts in finance; reports read them).
- Shared Decimal/locking/service patterns without cross-app circular imports.
- P019 faculty payouts and P020 dashboard can aggregate from one financial app.
- Migration complexity lower than a new app for R1.
- Domain separation achieved by **distinct models** (`Expense*` vs `Payment`/`Receipt`), not by a separate Django app.

**Placement resolved by C50 (D-P018-01):** Expense Category Master lives in `apps.finance`. Broader Expense* models remain future work under the same app unless a later decision reopens placement.

---

## 7. Expense category master (EX01)

### Implemented fields (P018-B1 / C50–C51)

| Field | Type | Notes |
| --- | --- | --- |
| id | BigAutoField | Category identifier |
| name | CharField(120) | Required |
| code | CharField(32) null | Optional short code; stored uppercased |
| description | TextField blank | Optional; app max 2000 |
| is_active | Boolean default True | Soft deactivate |
| created_by / updated_by | FK User SET_NULL | Audit actors |
| created_at / updated_at | DateTime | |

### Uniqueness (Resolved D-P018-03 / C50)

Organization-wide case-insensitive unique name (`Lower(name)`). Optional unique normalized code when supplied. Multiple absent codes allowed. If centres become first-class later, revisit whether uniqueness becomes per-centre.

### Management permissions (Resolved D-P018-02 / C50)

Director + Admin manage categories; Manager + Accountant (`FINANCE`) view only; Counsellor denied.

### Deletion policy

Activation/deactivation only — no hard delete. Inactive categories remain reserved for uniqueness and for future historical expenses (snapshot name and/or PROTECT FK + display name snapshot).

### Mandatory P018-B2 integration requirements — **implemented (C55–C56 / `finance.0015`)**

- `Expense.category` references `ExpenseCategory` with **`on_delete=PROTECT`**; **`category_name_snapshot`** (+ code snapshot) at create/submit.
- `Expense.centre` references `core.Centre` with **`on_delete=PROTECT`**; **`centre_name_snapshot`** (+ code snapshot).
- Inactive categories must **not** be selectable for **new** expenses.
- Historical expenses retain their original category representation; renaming a category must **not** rewrite historical snapshots.
- No historical expense backfill is authorized in B1.

### CapEx vs OpEx

Proposed seed list is **operational**. Computer/IT equipment may be capital in accounting terms — do **not** auto-classify every equipment purchase as OpEx. Faculty compensation is **not** a P018 category (EX20).

### Proposed initial categories (not seeded — D-P018-04 resolved: no production seeds)

1. Office Rent
2. Electricity
3. Internet and Telephone
4. Marketing and Advertising
5. Office Supplies
6. Computer and IT Equipment
7. Software and Subscriptions
8. Repairs and Maintenance
9. Housekeeping
10. Student Activities
11. Travel and Transportation
12. Professional Services
13. Bank Charges
14. Miscellaneous

---

## 8. Expense record architecture

### Expense entity — **implemented (B2/B2A + B3/B3A approval + B4/B4A payment settlement)**

Core (live): nullable `expense_number` until submit then immutable `EXP-YYYY-####`; category FK (+ snapshots); centre FK (+ snapshots); title, description, expense_date, vendor block, amount, optional due_date/GST fields, documents + missing reason, backdate reason; full `approval_status` lifecycle (DRAFT → `PENDING_APPROVAL` → APPROVED/REJECTED/CANCELLED per C57); denorm approval actors/reasons + `submission_version`; `funding_classification` (EX07 metadata only); actors/timestamps. See `EXPENSE_DATA_MODEL_PROPOSAL.md` §2.4–2.5.

### Immutability (proposed)

| Stage | Locked |
| --- | --- |
| After number allocation | `expense_number` forever |
| After submission | Material financial fields locked pending rejection/withdrawal rules (**open**) |
| After approval | Amount / tax totals locked without amendment workflow (**open**) |
| After any valid payment | Amount cannot fall below valid paid total |

### Constraints (proposed)

- Amount > 0; Decimal quantized to paise.
- Indexes: number, expense_date, approval_status, centre, category, vendor_name.
- Separate **approval_status** from derived **payment classification**.

---

## 9. Expense numbering (EX02)

| Rule | Spec |
| --- | --- |
| Format | `EXP-YYYY-####` (min 4 digits; no artificial max) |
| Year basis | Asia/Kolkata business year |
| Scope | Organization-wide uniqueness (**proposed** until centre scope approved) |
| Allocation | Counter row + `select_for_update` (FUP/MOT pattern); never `count()+1` / `max()+1` alone |
| Immutability | No reuse after committed creation |
| Timing | **Resolved (C55 / D-P018-06):** allocate at **submit**; drafts omit public number until then (`ExpenseSequence` + `select_for_update`). |

---

## 10. Centre and location (EX18)

**Repository fact (P018-CF / C54 + P018-B2):** `core.Centre` + membership scope helpers exist; **B2** enforces `Expense.centre` **PROTECT** + centre name/code snapshots. Branding label remains non-authoritative.

Sidebar “Anantapuramu” is **not** authorization. See **D-P018-05** / **C50** and `docs/CENTRE_FOUNDATION_SPECIFICATION.md` §7 (integration contract exercised by B2).

---

## 11. Approval lifecycle (EX05, EX04, EX06)

### Candidate states

**B2/B3 implemented (C57–C58):** submit → `PENDING_APPROVAL`; withdraw → `DRAFT` (creator/submitter; mandatory reason; retain EXP); approve/reject (Dir/Admin; self-decision block); reopen `REJECTED` → `DRAFT` then resubmit (`submission_version`++); cancel unpaid `APPROVED` → `CANCELLED` (Dir/Admin; mandatory reason; **blocked when POSTED payments** — C59/D-P018-18). **D-P018-13** approved amendments **deferred**. Payments: **B4 implemented (C60)**.

### Approved facts

- Every expense requires approval (EX05).
- Approvers: Director, Admin (EX04).
- Self-approval prohibited (EX06).

### Transitions requiring further approval (Open)

Approved-amendment / reapproval workflow — **D-P018-13 deferred** (B5+). Other B3 transitions resolved per **C57**.

### Approval history — **implemented (B3 / `finance.0016`)**

Append-only `ExpenseApprovalHistory`: event types SUBMIT/WITHDRAW/APPROVE/REJECT/REOPEN/CANCEL; from/to status; `submission_version`; actor; reason; amount/centre snapshots; unique idempotency key. Denorm fields on `Expense` for list/detail.

### Self-approval prevention (EX06) — **implemented (C57 / D-P018-14)**

Authoritative service layer blocks approve/reject when actor is `created_by`, `submitted_by`, or `incurred_by`. Creators may withdraw (no self-reject). Single eligible approver conflict: **block** — no automatic Director override.

---

## 12. Approval vs payment dimensions

Keep separate:

| Dimension | Values (proposed) |
| --- | --- |
| Approval | DRAFT / PENDING_APPROVAL / APPROVED / REJECTED (/ CANCELLED) |
| Payment classification (derived) | UNPAID / PARTIALLY_PAID / FULLY_PAID (+ exceptional reporting flags) |

Do **not** let users manually pick “Fully Paid” without payment rows. Derived from sum of valid expense payments.

Possible combinations include: approved unpaid; approved partial/full; pending approval with retrospective payment evidence; rejected with historical cash outflow needing reconciliation.

---

## 13. Already-paid expenses (EX07)

### Scenarios

| ID | Scenario | R1 posture |
| --- | --- | --- |
| A | Organization already paid vendor | **Required** — proof + subsequent approval |
| B | Employee paid personally (reimbursement) | **B4:** reimbursement payment kind only (D-P018-16 / C59); settlement ledger deferred |
| C | Organizational cash advance | **Deferred D-P018-17** |
| D | Already-paid then rejected | **Retain POSTED outflow; reconcile via reporting** (D-P018-18 / C59) |

Rules:

- Missing **invoice** reason (EX11) does **not** replace required **payment proof** for EX07.
- Employee personal spend ≠ organization cash outflow until reimbursement settlement.
- Rejection must not delete recorded organizational outflows.
- Retrospective entry ≠ automatic reimbursement authorization.

---

## 14. Supporting evidence and attachments

### Evidence types (proposed)

Supplier invoice/bill; payment confirmation; bank/UPI proof; staff reimbursement evidence; missing-invoice explanation text.

### EX11 vs EX07

- Ordinary unpaid expense: bill optional; missing reason mandatory if no upload.
- Already-paid (EX07): payment proof **mandatory**; invoice may still be missing with reason.

### Attachment architecture (proposed `ExpenseAttachment`)

Expense FK; optional payment FK; document_type; original/safe filename; content_type; size; uploaded_by/at; storage key; retention. Multiple attachments allowed. Private storage + authenticated download only. Formats/size **Open D-P018-19**. Storage backend **Open D-P018-20** (Render local disk not durable).

### Attachment security (proposed)

Server-side type/extension/content sniffing where practical; size limits; safe names; path traversal prevention; authz on download; malware strategy; failure handling; retention/replacement history; orphan cleanup. Do not store in public static.

---

## 15. Vendor and GST (EX12, EX19)

On expense: vendor_name (required); optional contact/phone/email; optional GSTIN; optional invoice number/date; optional taxable/CGST/SGST/IGST/other/total.

- No Vendor Master.
- Soft duplicate warning: normalized vendor + invoice number (not global invoice uniqueness).
- When tax fields supplied, validate arithmetic consistency.
- No automatic tax liability / ITC eligibility / GST filing.
- Tax recording ≠ statutory tax accounting (CA verification for production treatment).

---

## 16. Expense payments (EX08–EX10, EX16) — **implemented (B4 / C59–C60)**

### `ExpensePayment` (separate from student `Payment`)

Live in `finance.0017`: `EXPPAY-YYYY-####`; expense FK; amount; payment_date (≤ Asia/Kolkata today); modes CASH/UPI/BANK_TRANSFER/CARD; transaction reference (required non-cash); status POSTED/REVERSED; recorded_by/at; idempotency_key; Director reversal metadata; `is_retrospective` for EX07; optional attachment links.

### Payment numbering (D-P018-07 / C59)

Distinct `EXPPAY-YYYY-####` via `ExpensePaymentSequence`. Do **not** reuse PAY or MOT sequences.

### Modes (EX09)

Non-cash: mandatory transaction reference (D-P018-22 / C59). Cash voucher reference optional.

### Partial payments (EX10)

```
valid_paid = sum(valid POSTED expense payments)
outstanding = approved_amount − valid_paid
```

Rules: positive amounts; not exceed outstanding; exclude reversed; no further ordinary payments when outstanding is zero. Classify employee-funded vs org-funded explicitly if reimbursement approved.

### Classification (derived)

UNPAID / PARTIALLY_PAID / FULLY_PAID. Do not silently clamp negatives; surface overpayment anomalies.

### Reversal (EX16)

Director only; mandatory reason; confirm; preserve original identity/amount/date/mode/reference; set REVERSED + actor/timestamp/reason. **Full reversal only R1** (D-P018-23 / C59). Distinguishes record correction vs vendor refund vs reimbursement recovery vs chargeback. Reversal does **not** recover external funds. **Implemented B4A.**

---

## 17. Approved amendments (Open D-P018-13)

Compare: lock fields; require reapproval; cancel/recreate unpaid; audited amendment request (FeeChangeRequest pattern). Must not reduce below valid paid. Material rules need separate approval.

---

## 18. Recurring expenses (EX13)

Proposed `RecurringExpense`: title, category, centre, vendor, expected amount, frequency, next due, start/end, active, notes.

Proposed `RecurringExpenseOccurrence` (candidate): period identity, expected due, actual expense FK, uniqueness per recurring+period.

**No** auto-generate / auto-approve / auto-pay / background jobs. Duplicate occurrence prevention required. Frequencies and missed-period rules Open D-P018-27…29.

---

## 19. Dates and backdating (EX14, EX15)

Separate: expense_date, invoice_date, due_date, payment_date, created_at, approved_at, reversed_at. Asia/Kolkata business dates. Do not overwrite payment dates on reverse. Backdating: mandatory reason; roles/limits/closed periods Open D-P018-25…26. Do not invent period locking without approval.

---

## 20. Permissions and record scope

See `EXPENSE_SECURITY_PERMISSION_MATRIX.md`.

Approved: create (Director/Admin/Manager/Accountant), approve (Director/Admin), pay (Director/Admin/Accountant), reverse (Director), no self-approval.

Centre scope must apply to list/search/filter/aggregate/detail/download/approve/pay/reverse/edit/report. Direct URL same enforcement. Gap: no centre authz today.

---

## 21. Transactions, concurrency, audit

- Expense-first locking for expense financial ops (not admission-first).
- Atomic DB changes + durable history in same transaction where possible.
- External file upload outside DB rollback — document compensate/orphan cleanup.
- Idempotency keys for create/submit/approve/pay/reverse/occurrence.
- PostgreSQL concurrency verification required later; SQLite ≠ proof of row locks.
- Durable evidence = domain rows; log-only `emit_*` ≠ audit table (preserve B19/P021).

---

## 22. Reporting, dashboard, P019/P020

### EX17 measures (do not sum overlapping metrics) — **Implemented P018-B6 / C63–C64**

Submitted; pending approval; approved obligations; actual org-funded payments; approved unpaid; partially paid; reversed amounts; retrospective awaiting approval; rejected historical outflows; reimbursement obligations if approved.

Authoritative definitions: `docs/EXPENSE_REPORTING_METRIC_DICTIONARY.md`. Workspace: `docs/EXPENSE_REPORTING_SPECIFICATION.md`.

### Date bases

Expense-date vs payment-date vs reversal-date reporting — label clearly. Gross / valid / reversal adjustments / net. Historical as-of payable reconstruction **not** implemented (ER17 / C63).

### Dashboard KPIs — **Implemented P018-B7 / C65–C66**

Expense Overview on Operations Dashboard: current-month approved obligations and valid payments; current vendor/reimbursement payables; pending approval; retrospective recognition pending; action centre (including recurring due/overdue/upcoming); six-month trend; category analysis; today’s payments; recent expenses. Spec: `docs/EXPENSE_DASHBOARD_SPECIFICATION.md`. Reuses B6 report services — **no duplicate formulas**.

### P019

Faculty compensation authoritative under P019 — never duplicate as P018 Expense. P020 aggregates fee collections, expense outflows, and faculty payouts as **separate series**.

### P020 contract (future)

Student collections; outstanding fees; approved expense obligations; org-funded expense payments; faculty obligations/payments; reversal adjustments; net operating cash movement. Do **not** equate outstanding fees with cash available or label collections−expenses as accounting profit.

---

## 23. UI / design / responsive

Preserve design system: Navy `#071B36`, Teal `#167D83`, Blue `#225B78`, Green `#86AE62`; Inter / Plus Jakarta Sans; Bootstrap 5.3; Icons; existing logo/fonts.

Workspace: Register, Recurring, Reports, Categories (single Expenses sidebar). Register columns: number, date, title, category, vendor, centre, classification, amount, valid paid, outstanding/recognition balance, approval status, payment class, actions.

Viewports accepted for B6A: 320, 375, 390, 768, 1024, 1440, 1920 — **112 combinations / 0 overflow / 0 console** (`docs/verification/p018-b6a/`).

---

## 24. ORM performance (P017-B4A lessons)

Scoped querysets; grouped aggregation; `select_related` / `prefetch_related`; no per-expense payment/history/attachment N+1; no join multiplication; no unauthorized prefetch. Benchmarks at 10 / 100 / 500 / 1000 expenses with partial payments, approvals, reversals, attachments. No unapproved indexes in architecture phase.

---

## 25. Testing strategy (future)

See implementation plan matrix: categories, numbering, CRUD, scope, self-approval, transitions, retrospective proof, reimbursement classification, partial/overpay/duplicate pay, reverse, backdate, tax math, attachments, recurring dupes, reports, permissions, GET immutability, atomic rollback, PostgreSQL concurrency plan, ORM, responsive.

Mandatory future E2E A–J documented in plan (₹10,000 ordinary; ₹34,300 partial; reverse; full settle; self-approval; already-paid; employee-funded; centre isolation; recurring dupe; cross-period reverse). **Not executed in P018-A.**

---

## 26. Architecture acceptance (ARC01–ARC45)

Documented and evaluated in `docs/verification/p018-a/README.md`.

---

## 27. Stop condition

P018-A ends at documentation. No expense models, migrations, routes, UI, seeds, or commits under this task. Wait for architecture acceptance and explicit P018-B1 authorization.
