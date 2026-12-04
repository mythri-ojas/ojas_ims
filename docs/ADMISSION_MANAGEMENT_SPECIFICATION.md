# Admission Management Specification (Phase A — Design Proposal)

**Task:** OjasIMS-R1-P014  
**Status:** Phase B implemented (C25); P014A acceptance checkpoint  
**Branch:** `feature_1` (P013A `0bc5339`; P014A checkpoint authorized after verification)  
**Surface:** `/admissions/`

Phase A gates approved and implemented as **P014-N**: admissions without payments/receipts.

---

## 1. Business purpose

Admission Management is the authoritative record of enrolled students against training batches. It prepares:

| Consumer | Use |
| --- | --- |
| Operations Dashboard | Live Total Admissions / Latest Admissions |
| Enquiry workflow | Convert enquiry → admission (status `CONVERTED` with a real row) |
| Batches | Enrolment counts; capacity rules (B17) |
| Finance (later) | Agreed fee baseline; payments; dues; receipts |

Roadmap mapping (from `docs/DEVELOPMENT_ROADMAP.md`):

| Roadmap # | Feature | Proposed in P014? |
| --- | --- | --- |
| 10 | Student registration | **Yes** (fields on Admission for R1) |
| 11 | Direct admission | **Yes** if B7 allows |
| 12 | Enquiry-to-admission conversion | **Yes** |
| 13 | Initial fee collection | **Gate** — include only if payment/receipt rules approved |
| 14 | Admission listing and details | **Yes** |
| 15–18 | Dues, later payments, receipts, fee-change approval | **Defer** unless explicitly pulled into P014 with B6/B8 |

Out of scope for P014 unless approved in §22: revenue dashboard, expenses, faculty salary, certificates, GST/legal invoice text (B11), permanent delete of admissions.

---

## 2. Existing architecture (inspection)

| Area | Finding |
| --- | --- |
| `apps.admissions` | **Installed stub** — empty `models.py`; `admission_list` login-only placeholder template; no migrations |
| Student model | **None** — proposal P11: keep student profile inside `admissions` unless a shared person record is approved |
| `enquiries.Enquiry` | Working: `ENQ-YYYY-####`, name, mobile, one course, statuses including `CONVERTED` (status only — **no admission row**) |
| `batches.Batch` | P013: immutable `batch_number`, course/faculty FKs, statuses SCHEDULED/ONGOING/COMPLETED/CANCELLED, optional `max_capacity` |
| `courses.Course` | Name + `course_code` + `is_active`. **No standard fee** (B3 remainder) |
| `finance` | Empty stub — intended home for Payment / Receipt rows (proposal P13) |
| `audit` | Empty — use `created_by` / `updated_by` like Faculty/Batch until audit events are defined |
| Permissions | Enquiry convert = Admin/Manager/Director; admissions views are login-only today (security gap to close) |
| Dashboard | Total Admissions / Latest Admissions / Action Centre unavailable |
| Prototype | `localStorage` admissions `OJA####` / demo `ADM-001`; create requires initial payment + receipt `MOT…`; Pay Due; email/qualification on admission |
| Sidebar | **Admissions** link already present |

**Conclusion:** Implement `Admission` inside existing `apps.admissions`. Do not create a second students app for R1. Do not copy prototype `localStorage`, demo fees, or client-side money math into Django.

---

## 3. Recommended application location

| Option | Verdict |
| --- | --- |
| Existing `apps.admissions` | **Recommended** — matches installed app, URLs, sidebar |
| New `apps.students` | Rejected for R1 unless shared person record is approved (P11) |
| Hang admissions on `enquiries` | Rejected — admissions outlive enquiry UX; finance keys off admission |
| Put Payment on Admission as JSON | Rejected — money belongs in `finance` with proper rows |

### Proposed folder structure (Phase B, after approval)

```text
apps/admissions/
  models.py                 # Admission (+ optional thin Student if approved)
  forms.py
  listing.py
  services.py               # number allocate; convert enquiry; eligibility
  views.py
  urls.py
  admin.py
  migrations/0001_initial.py
  templates/admissions/
    admission_list.html
    admission_form.html
    admission_detail.html   # if View screen approved
  tests/
    test_admission_management.py

apps/finance/               # only if initial payment is in P014 scope
  models.py                 # Payment (+ receipt_no)
  migrations/0001_initial.py
  ...
```

Pattern mirrors Batch Management: forms + listing + services + role checks + focused tests.

---

## 4. Proposed Admission model (R1)

Student identity lives **on the admission row** for Release 1 (roadmap #10 without a separate Student table), unless you approve a `Student` model in the same app.

```text
Admission
  id (PK)
  admission_number          — unique, immutable, server-assigned (B7)
  student_name
  mobile                    — validate_indian_mobile
  email?                    — optional; admission-only (does not expand Enquiry / B2)
  qualification?            — optional; admission-only
  course                    — FK courses.Course PROTECT (must match batch.course)
  batch                     — FK batches.Batch PROTECT
  enquiry                   — FK enquiries.Enquiry PROTECT null/blank (conversion path)
  admission_date            — DateField
  agreed_fee                — DecimalField (money; server-side only)
  status                    — ACTIVE / CANCELLED (see §15; B9)
  remarks                   — optional
  created_at / updated_at
  created_by / updated_by   — SET_NULL
```

### Field inclusion matrix

| Field | Proposal | Notes |
| --- | --- | --- |
| `admission_number` | **Required** | Format **blocked by B7** |
| `student_name`, `mobile` | **Required** | Reuse Indian mobile validator |
| `email`, `qualification` | **Optional** | Prototype has them; keep off Enquiry (B2 stays open) |
| `batch` | **Required** | Source of faculty/schedule; course must equal `batch.course` |
| `course` | **Required** | Denormalized FK for filters/history; validated against batch |
| `enquiry` | **Optional** | Set on conversion; unique open conversion rules TBD |
| `agreed_fee` | **Required** | Decimal; no client-side fee math |
| `standard_fee` snapshot | **Exclude** until Course fee (B3) exists |
| `status` | **Include** | At least ACTIVE / CANCELLED if cancellation is in scope |
| Documents / Aadhaar / photo | **Exclude** | README notes storage later |
| Faculty free text | **Exclude** | Come from `batch.faculty` |

### Constraints (proposed)

- `on_delete=PROTECT` for course, batch, enquiry.
- Unique `admission_number`.
- Clean: `course_id == batch.course_id`.
- New admissions only against batches with status `SCHEDULED` or `ONGOING` (COMPLETED/CANCELLED not selectable).
- Historical rows keep FKs when a batch later completes.

---

## 5. Separate Student model?

| Option | Verdict |
| --- | --- |
| A. Fields on `Admission` only | **Recommended for R1** — matches P11; one enrolment = one row |
| B. `Student` + `Admission` FK | Better if one person has many admissions later; needs extra screens |
| C. New `students` app | Rejected until shared person ownership is approved |

**Proposal A1:** Option A unless you require Option B in Phase B.

---

## 6. Admission number (B7) — blocked

README / prototype conflict:

| Source | Pattern |
| --- | --- |
| Prototype create | `OJA` + 4 digits (`nextId`) |
| Prototype demo data | `ADM-001` |
| Enquiry precedent | `ENQ-YYYY-####` |
| Receipts (B6) | `MOT` continuing sequence (e.g. `MOT1464`) — **not** admission numbers |

**Recommendation A2 (needs approval):** `ADM-YYYY-####` (calendar year, zero-padded sequence, server-side, immutable). Collision/retry similar to batch numbers. Do **not** use prototype browser `nextId`.

Also decide:

| Question | Recommendation |
| --- | --- |
| Direct admission without enquiry? | **Yes** (README); enquiry optional |
| Same mobile, multiple active admissions? | **Allow** until B16-style policy is set for admissions |
| Year boundary reset? | Reset sequence per calendar year (like enquiry intent) |

**Gate:** Phase B must not invent a format. Approve A2 or supply the official format + starting rules.

---

## 7. Batch eligibility and capacity (B17)

From P013 §20:

| Rule | Proposal |
| --- | --- |
| Eligible statuses | `SCHEDULED`, `ONGOING` |
| Course match | Admission.course == Batch.course |
| Faculty | Display from batch; not editable free text |
| `max_capacity` null | No seat limit |
| `max_capacity` set | **Needs B17:** hard block vs warn-only vs ignore in P014 |

**Recommendation A3:** Soft display of “enrolled / capacity” on form when `max_capacity` is set; **hard block** when enrolled count would exceed capacity — only if you approve B17 enforcement now. Otherwise leave optional capacity informational only.

Enrolled count = admissions with status ACTIVE (exclude CANCELLED).

---

## 8. Enquiry conversion

| Topic | Proposal |
| --- | --- |
| Entry points | Enquiry list/detail action “Convert to Admission”; New Admission with optional enquiry prefill |
| Prefill | Name, mobile, course from enquiry; batch filtered to that course |
| Atomic write | Create Admission + set enquiry `status=CONVERTED` + clear next follow-up in one `transaction.atomic()` |
| Roles | Reuse `can_convert_enquiries` (Admin / Manager / Director) **or** align with admission manage roles — **needs approval** |
| Already CONVERTED | Block second conversion unless a new admission against a new course/batch is explicitly allowed |
| Direct path | No enquiry FK; any role that can create admissions |

Do not treat setting `CONVERTED` alone as an admission (current gap).

---

## 9. Money: agreed fee and payments

### 9.1 Agreed fee

- Store `agreed_fee` as `Decimal` on Admission (C8).
- Without Course standard fee (B3), **do not** invent a catalogue price; user enters agreed fee.
- When B3 lands later, standard fee may default agreed fee — not in P014 unless B3 fee column is approved now.

### 9.2 Initial payment and receipts (roadmap #13 / #17)

Prototype requires payment amount > 0 and ≤ agreed fee, modes Cash / Online / Multi, and prints a receipt.

| Option | Scope | Blockers |
| --- | --- | --- |
| **P014-N (narrow)** | Admission CRUD + conversion + list/detail; **no** Payment model | Dues KPIs stay unavailable or show “no payments yet” |
| **P014-F (full)** | Narrow + `finance.Payment` + initial payment on create + receipt number | **B6** receipt format/start; payment modes; print template without GST invention (B11) |

**Recommendation A4:** Prefer **P014-N** for the first admissions checkpoint so B7/B9 can land without waiting on B6/B8/B11. Schedule initial fee collection as the next approved task.  
If business requires admission+payment together, approve **P014-F** and B6 in the same gate.

### 9.3 Fee change after payment (B8 / C29)

**P015-B3 implemented:** After payment history exists, direct `agreed_fee` edits stay locked. Counsellors submit `FeeChangeRequest`; Admin/Director approve or reject. Pending requests do not change balances. Approval revises `agreed_fee` through `apply_agreed_fee_from_approval` only. See `docs/FINANCE_PAYMENT_SPECIFICATION.md` §16.

**P017-B3.4 / B3.4A (C44 / SR01–SR04 / TC05):** Direct admission-form fee edits that would move outstanding **0→positive** are rejected; require FeeChangeRequest (eligibility expanded for no-payment-history zero-outstanding cases). Direct pre-payment reductions that would settle outstanding to zero while an OPEN follow-up **or** PENDING reopened review exists are rejected; require FeeChangeRequest. Gates run under admission lock in authoritative services/forms.

---

## 10. Cancellation (B9)

README: admission cancellation restricted to Director.

| Topic | Proposal |
| --- | --- |
| Status | `CANCELLED` (keep row; no hard delete) |
| Who | **Director only** (superuser as Admin≠Director unless you treat superuser as Admin and still deny cancel — **needs confirmation**) |
| Effects | Excluded from enrolled counts; no cascade delete of payments if they exist |
| Reactivate | Out of scope unless approved |

**Gate:** Confirm B9 as Director-only cancel via status, not delete.

---

## 11. Permissions (proposed)

| Action | Proposed roles |
| --- | --- |
| View list / detail | Same as enquiry view (all current roles including Finance) |
| Create / edit (non-financial fields) | Align with Faculty/Batch manage: Admin, Manager, Coordinator, Director — **or** include Counsellor/Receptionist for front-desk admits — **needs approval** |
| Convert enquiry | Keep Admin / Manager / Director (`can_convert_enquiries`) |
| Cancel admission | Director only (B9) |
| Record payment (if in scope) | Tighter set; Finance may record or view-only — **needs approval** |

Server-side `@login_required` + `role_required`; CSRF on all POST. Close today’s login-only gap on `admission_list`.

---

## 12. Screens (staff UI)

| Screen | Proposal |
| --- | --- |
| Admission list | Summary cards (total; today; active; cancelled — **not** fake dues if no payments); search name/mobile/number; filters course/batch/status/date; pagination 10/20/50 |
| New Admission | Student block; batch select (eligible only); read-only course/faculty/schedule from batch; agreed fee; optional enquiry link |
| Edit | Allow schedule/student corrections per rules; **never** regenerate `admission_number`; restrict fee edits per B8 |
| Detail / View | Read-only summary; payment history section empty or linked when finance exists |
| Convert from Enquiry | Prefill wizard or redirect to New Admission with `?enquiry=` |

Match shell/design tokens; no prototype indigo; no cards in hero; reuse listing patterns from Batches/Courses.

Dashboard (same task or immediate follow-up once model exists):

- Total Admissions = count ACTIVE (or all non-cancelled — **confirm**)
- Latest Admissions table live
- Action Centre still needs payment/batch grouping — may stay partial

---

## 13. Prototype vs Django (do not copy)

| Topic | Prototype | Django proposal |
| --- | --- | --- |
| Storage | `localStorage` | PostgreSQL via ORM |
| Admission id | `OJA####` / `ADM-001` | Approved B7 format only |
| Standard fee | From demo course.fee | Absent until B3 |
| Payment required on create | Yes | Only if P014-F + B6 |
| Faculty | Free text / batch demo | `batch.faculty` FK |
| Multi-course enquiry | Yes | Single course already in Django |
| Receipt MOT | Client sequence | Server B6 |

---

## 14. Services (Phase B sketch)

```text
allocate_admission_number(admission_date) -> str
assert_batch_eligible(batch) -> None
create_admission(...) -> Admission
convert_enquiry_to_admission(enquiry, batch, agreed_fee, ...) -> Admission
cancel_admission(admission, user) -> Admission
```

If P014-F: `record_initial_payment(admission, payment_dto)` inside the same atomic block as create.

---

## 15. Status and lifecycle

```text
ACTIVE  --(Director cancel)-->  CANCELLED
CANCELLED  (terminal for R1)
```

No “completed student” status in P014 (certificates later). Batch COMPLETED does not auto-cancel admissions.

---

## 16. Testing plan (Phase B)

- Isolated `config.settings.test` only; no production DB.
- Number uniqueness + immutability on edit.
- Batch eligibility; course/batch mismatch rejected.
- Direct create; enquiry conversion atomic + CONVERTED.
- Permission matrix (view/manage/convert/cancel).
- CSRF + POST-only cancel.
- Full regression suite green; additive migrations only.
- Browser verification → `docs/verification/p014/`.

---

## 17. Documentation updates (Phase B)

`DEVELOPMENT_STATUS.md`, `FEATURE_GAP_ANALYSIS.md`, `DATABASE_MODEL_REVIEW.md`, `DASHBOARD_SPECIFICATION.md`, `DECISION_LOG.md` (new Confirmed id when gates pass), this file → Phase B implemented.

---

## 18. Implementation plan (Phase B — after approval)

1. Resolve §22 gates (especially B7, B9, scope P014-N vs P014-F, manage roles, B17).  
2. `Admission` model + migration in `apps.admissions`.  
3. Permissions + URLs + list/form/detail + services.  
4. Enquiry conversion path.  
5. Dashboard Total / Latest Admissions wiring.  
6. Optional: finance Payment + B6 if P014-F.  
7. Tests + isolated migrate + browser pass.  
8. Stop before the next roadmap item not in the approved scope.

---

## 19. Pending business approvals (Phase B gate)

| ID | Decision | Recommendation |
| --- | --- | --- |
| **B7 format** | Admission number pattern + year reset? | **`ADM-YYYY-####`**, immutable, server-side |
| **B7 direct** | Allow admission without enquiry? | **Yes** |
| **Scope** | P014-N (no payments) vs P014-F (initial payment + receipt)? | **P014-N** first |
| **B6** | Receipt `MOT` start number + reset rules | Required only if P014-F |
| **B9** | Cancel = Director-only status? | **Yes** |
| **B3 fee** | Add Course.standard_fee now? | **No** — agreed fee only |
| **B8** | Fee change after payment | Defer workflow; lock fee if payments exist |
| **B17** | Enforce `max_capacity`? | Approve hard block / warn / defer |
| **Manage roles** | Who may create/edit admissions? | Propose Batch-like manage **or** front-desk inclusive set |
| **Convert roles** | Keep convert = Admin/Manager/Director? | **Yes** |
| **Student model** | Separate `Student` vs fields on Admission? | **Fields on Admission** |
| **Email / qualification** | On Admission? | Optional yes |
| **Dashboard count** | Total = all vs ACTIVE only? | Propose **ACTIVE only** for “Total Admissions” |
| **B1, B2, B4, B16** | Unrelated | Stay open |
| **B11** | GST / legal lines | Stay open; no fake tax on receipts |

---

## 20. Acceptance criteria (Phase B — after gates)

- [x] Admission model in `apps.admissions` with approved fields only  
- [x] Server-side unique immutable admission numbers (B7)  
- [x] Direct admission and/or enquiry conversion per approvals  
- [x] Batch eligibility + course consistency  
- [x] List/search/filters/pagination; create/edit/detail as approved  
- [x] Cancel rules per B9  
- [x] Dashboard admission KPIs live for approved metrics  
- [x] Payments/receipts deferred (P014-N)  
- [x] Tests + isolated migrations green (**148 passed** at P014A)  
- [x] Docs updated; deferred decisions left open  

---

## 21. Phase A baseline verification

| Check | Result |
| --- | --- |
| P013A checkpoint | `0bc5339` feat(batches): implement batch management and dynamic batch numbering |
| Working tree | Clean at Phase A start |
| Tests at P013A | **138 passed** |
| Admissions app | Stub only — no Admission model |
| Production | Not contacted |

---

## 22. Architecture note — student fields on Admission (C25 / P11)

R1 stores `student_name`, `mobile`, optional `email`/`qualification` **on the Admission row**, not a separate `Student` table.

| Topic | Implication |
| --- | --- |
| Repeat admissions / multiple courses | Same person may appear as multiple Admission rows (new number each time); no shared person PK |
| Duplicate student information | Name/mobile may be retyped; mobile is not unique across admissions |
| Student identification | Operational id is `admission_number`; mobile is searchable but not a person master key |
| Future payments | Prefer `Payment.admission` FK; aggregating “all payments for a person” needs mobile/name matching or a later Student model |
| Consolidated reporting | Person-level reports are approximate until a shared student profile exists |

No model restructure in P014A. Critical finance blocker: payments must key off Admission (and later may need a Student link if multi-admission person reporting is required).

---

## 23. P014A acceptance notes

| Topic | Result |
| --- | --- |
| Capacity counts | **ACTIVE** admissions only; cancelled free a seat |
| Historical batch edit | Allowed when batch unchanged after COMPLETED/CANCELLED |
| Concurrent seat race | Integrity/retry covers numbers; **PostgreSQL last-seat race not verified** (SQLite tests only) |
| Enrolled count on Batch list UI | Not a dedicated column yet; form labels show `enrolled/capacity` |
| Payments | Explicitly unavailable on detail/dashboard |

---

## 24. Finance readiness assessment (P015 docs only)

Do **not** implement in P014A. Dependencies for Payment Management:

1. `Admission.agreed_fee` is the fee baseline (not amount paid).  
2. Course standard fee still blocked by **B3**.  
3. Proposed `finance.Payment` → `Admission` (`PROTECT`), append-only installments.  
4. Modes, txn ids, and multi-payment splits need approval.  
5. Outstanding = agreed_fee − sum(successful payments); no fabrication until Payment exists.  
6. Receipt numbers blocked by **B6** (`MOT…` start/reset).  
7. Fee change after payment blocked by **B8**.  
8. Cancel after payment: keep CANCELLED status; refunds/reversals undefined — must not auto-delete payments.  
9. Accountant/Finance write roles and audit events still open (B15 / audit app).  
10. Multi-admission student identity (see §22).

**P015-A (1 December 2026):** Full architecture proposal recorded in `docs/FINANCE_PAYMENT_SPECIFICATION.md`.

**P015-B1 (1 December 2026 / C26):** Collect Payment against existing admissions; fee summary and payment history on detail/list; `standard_fee_at_admission` snapshot on create; temporary lock of `agreed_fee` after payment; cancel blocked when payment history exists. Initial payment on New Admission, B8 fee-change UI, reversals, and MOT receipts remain out of scope.

**P015-B2 (1 December 2026 / C27):** Optional initial payment on New Admission and enquiry conversion for Admin/Director only (`can_offer_initial_payment`). Reuses `record_payment` inside `create_admission_with_optional_payment` (atomic with enquiry CONVERTED). Fee section shows standard fee from Course Master, agreed fee, and remaining preview (server remains authoritative). No MOT receipts; payment numbers remain internal. B8/reversals/refunds still out of scope.

**P015-B3 (2 December 2026 / C29):** Fee-change request history and pending banner on admission detail; Counsellor “Request Fee Change” when payment history exists and no pending request; Admin/Director workspace under `/finance/fee-change-requests/`. MOT receipts still out of scope.

**P015-B4 (2 December 2026 / C30):** Director Reverse action on payment history; reversed rows remain listed with reason/actor/timestamp; valid paid/outstanding use POSTED only. Cancel remains blocked while any payment history exists (including fully reversed). Fee-edit lock also remains after all payments are reversed.

**P016-A (2 December 2026):** Official MOT receipt architecture only — see `docs/PAYMENT_RECEIPT_SPECIFICATION.md`.

**P016-B1 (2 December 2026 / C31):** `finance.Receipt` + MOT sequence starting MOT20270.

**P016-B2 / B2A (2 December 2026):** When receipt cutover is active, Collect Payment / initial payment / conversion issue MOT in the same TX as `record_payment`. Payment history shows official receipt or “No official receipt”. Reverse blocked while ISSUED receipt exists (until B4). Default issuance off. Accepted under P016-B2A.

**P016-B3 / B3A (2 December 2026):** Payment history links View / Print / PDF for authorized roles when an official receipt exists. Receipt detail + A5 print stylesheet + ReportLab PDF download. Confirmation messages include receipt detail URL. Accepted under P016-B3A (`3148db6`).

**P016-B4 / B4A (2 December 2026):** Payment history shows Issued/VOID labels and void metadata for reversed receipt-bearing payments. Director reverse UI warns that the associated MOT receipt will become VOID. Automatic VOID is performed inside `reverse_payment` (no manual VOID control). Accepted under P016-B4A.

**P017-A (2 December 2026):** Architecture for admission fee schedules, overdue classification, and fee follow-ups — documentation only. Future admission-detail sections specified in `docs/FEE_DUES_FOLLOWUP_SPECIFICATION.md`. No template changes in P017-A.

**P017-B1 (2 December 2026):** Fee Dues outstanding listing links to existing admission detail and collect payment. Admission detail financial figures remain the authoritative reconciliation target (agreed / POSTED paid / outstanding / derived payment status). No installment or follow-up sections added to admission detail.

**P017-B2.2 (2 December 2026):** Admission detail gains a **Fee installment schedule** section (draft-only). Configure/Revise Draft / View Schedule / history link to finance URLs. Current financial values remain authoritative; draft snapshots shown separately with stale-draft warning. Activation unavailable. No change to payment history or fee-change flows.

**P017-B2.5 / B2.5A (3 December 2026):** Admission detail fee summary shows scheduled due breakdown (confirmed overdue / due today / upcoming / unscheduled / review-required) and installment derived paid/remaining/status/due/aging when an operational or review schedule exists. Draft commitments are not presented as confirmed overdue. Payment history / collect / reverse / fee-change flows unchanged. Operational activation still unavailable.

**P017-B2A (3 December 2026):** Consolidated installment acceptance; no admission template changes. Operational activation remains unavailable pending explicit authorization.

**P017-B3.1 / B3.1A (3–4 December 2026):** Fee follow-up models reference `Admission` via PROTECT FK. No admission schema or template changes. No operational follow-up UI. Foundation ACCEPTED under C41.

**P015-B2A (2 December 2026):** Acceptance confirmed atomic rollback, dual-permission initial payment, and B1 safeguards retained. Admission edit may still change batch after payment (capacity/eligibility only).

**P015-B2F (2 December 2026 / C28):** `Payment.batch_at_payment` captures enrolment batch at post time. Batch transfer no longer moves historical collection attribution. Payment history shows payment-time batch vs current enrolment batch; null = unknown historical.
