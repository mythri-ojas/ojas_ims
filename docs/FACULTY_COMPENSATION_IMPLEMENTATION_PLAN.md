# Faculty Compensation Implementation Plan (P019)

**Status:** **P019 COMPLETE for R1 development (C69–C81)** — B1–B6A + BA consolidated acceptance. Evidence `docs/verification/p019-ba/`. Schema freeze `finance.0022`. Production deployment **NOT AUTHORIZED**. **P020 not started.**
**Parent:** `docs/FACULTY_COMPENSATION_SPECIFICATION.md`

---

## 1. Phase overview

| Phase | Objective | Schema? | Stop until authorized |
| --- | --- | --- | --- |
| **P019-A** | Architecture & FC01–FC22 | No | **COMPLETE** when docs accepted |
| **P019-B1** | Agreement master (FIXED + PERCENT config) | Yes | **ACCEPTED (C69–C70)** |
| **P019-B2** | Entitlement create/submit + base snapshot | Yes | **ACCEPTED (C71–C72)** |
| **P019-B3** | Entitlement approval / rejection | Yes | **ACCEPTED (C73–C74)** |
| **P019-B4** | Payouts & Director reversal | Yes | **ACCEPTED (C75–C76)** |
| **P019-B5** | Register + compensation reports | Read-only / none | **ACCEPTED (C77–C78)** |
| **P019-B6** | Optional dashboard compensation strip | Read-only | **ACCEPTED (C79–C80)** |
| **P019-BA** | Consolidated acceptance | No | **ACCEPTED (C81)** |

Do **not** start P020 from this plan.

---

## 2. Phase detail

### P019-A — Architecture (this task)

- Objective: Repository-grounded FC01–FC22; close B4 scheme openness for architecture; keep B10 labelling safe.
- Scope: Documentation + decision log + evidence pack only.
- Dependencies: P018-BA / C67 verified.
- Schema: None.
- Stop: No B1 code.

### P019-B1 — Agreement master — **ACCEPTED (C69–C70)**

- Models: `FacultyCompensationAgreement` + sequence + change history (`finance.0019`).
- UI: register/create/revise/detail/activate/deactivate; Centre + Faculty + Course required.
- FCA allocated on activate; overlapping ACTIVE (faculty+course+centre) rejected.
- No entitlement calculation engine beyond validation of scheme fields.
- No payouts.

### P019-B2 — Entitlement drafting — **ACCEPTED (C71–C72)**

- Models: `FacultyCompensationEntitlement` + sequence + approval history (`finance.0020`).
- Sequences: `FCE-YYYY-####` on submit.
- FIXED → obligation = fixed_amount.
- PERCENT → compute base from POSTED payments with `batch_at_payment` in scope; snapshot base + rate + amount.
- Exclude NULL attribution and REVERSED payments.
- Draft/submit/withdraw only; approval deferred to B3; payouts deferred to B4.

### P019-B3 — Approval — **ACCEPTED (C73–C74)**

- Director/Admin approve/reject; FC10 self-approval block (created_by/submitted_by).
- Reject → reopen to draft; cancel APPROVED unpaid (D-P019-18); append-only history incl. `REOPENED`.
- Decision metadata on entitlement (`finance.0021`). No payouts.

### P019-B4 — Payouts — **ACCEPTED (C75–C76)**

- Models: `FacultyCompensationPayout` + sequence (`finance.0022`).
- `FCPAY-YYYY-####`; partial allowed; overpay blocked; modes + non-cash reference; Director reverse.
- Optional proof attachments deferred (D-P019-08); durable object storage remains production blocker.

### P019-B5 — Reporting — **ACCEPTED (C77–C78)**

- Obligations vs payouts vs reversals separately labelled.
- Batch contribution helper labelled **not net profit**.
- Exclude ordinary expenses (P020).
- Historical as-of outstanding deferred.

### P019-B6 — Dashboard (compensation-only)

- Optional strip on Operations Dashboard or Faculty workspace.
- Unauthorized metrics hidden.
- Must not merge into Expense Overview totals.

### P019-BA — Consolidated acceptance — **ACCEPTED (C81)**

- Matrix **310**, E2E A–Y, browser **196/0/0**, suite **929**, migration freeze at `0022`, ORM/regression re-verified.
- Evidence: `docs/verification/p019-ba/`.
- Faculty Compensation Management **development accepted**; production **not authorized**.
- No new features; no BA migration; P020 remains out of scope until separately authorized.

---

## 3. Recommended decisions (D-P019) — architecture acceptance

These recommendations are **accepted for architecture** under **C68**. Implementation still waits for each B-phase authorization.

| ID | Recommendation |
| --- | --- |
| D-P019-01 | Place compensation models in `apps.finance` (not Expense tables; not new app). |
| D-P019-02 | Support FIXED and PERCENT_COLLECTIONS schemes (closes B4 scheme openness). |
| D-P019-03 | Allocate `FCE` on entitlement submit; agreements may use separate optional number or id until activate — **recommend** `FCA-YYYY-####` on agreement activate in B1. |
| D-P019-04 | Reject overlapping ACTIVE agreements for same faculty + batch (or same faculty + null batch org-wide). |
| D-P019-05 | One payout settles one entitlement in R1 (no multi-entitlement allocation table). |
| D-P019-06 | Sidebar: add **Faculty Compensation** under Finance area adjacent to Expenses (exact label). |
| D-P019-07 | Percent rate precision: `max_digits=5, decimal_places=2` (0.01%–100.00%); amount quantize to 2 dp half-up. |
| D-P019-08 | Payout proof: same attachment policy class as expense payment proofs (extensions/size); durable object storage remains production blocker. |
| D-P019-09 | Manager may view payout proofs when Centre-authorized; cannot record/reverse. |
| D-P019-10 | Historical access after membership revocation: deny ongoing mutation; read of historical rows follows CF expense accepted policy (document parity in B2). |
| D-P019-11 | Entitlement period for PERCENT defaults to custom inclusive date range (not automatic calendar month) in B2 unless product later requests presets. |
| D-P019-12 | Batch contribution report deferred to B5; label never “profit”. |
| D-P019-13 | No faculty compensation seeds. |
| D-P019-14 | No automatic scheduler in R1. |
| D-P019-15 | Coordinator excluded from compensation finance roles (matches expense create exclusion relative to faculty-manage). |
| D-P019-16 | Self-approval block includes created_by and submitted_by only (no incurred_by unless introduced). |
| D-P019-17 | Payout `payment_date` ≤ Asia/Kolkata today; backdate with mandatory reason (Director/Admin) — mirror expense payment posture. |
| D-P019-18 | Cancel APPROVED unpaid entitlements: Director/Admin + reason; block when POSTED payouts exist. |
| D-P019-19 | Do not alter student Payment, MOT, Fee Dues, or Expense schemas for P019. |
| D-P019-20 | P020 combined series explicitly out of scope. |

---

## 4. Dependencies

| Dependency | Status |
| --- | --- |
| Faculty Master | Implemented (C23) |
| Batches + faculty FK | Implemented (C24) |
| Payment batch snapshot | Implemented (C28) |
| Centre Foundation | Implemented (C52–C54) |
| Expense Management | Development accepted (C67); must remain separate |
| Object storage | Production blocker |
| Isolated PostgreSQL concurrency | Pending |
| P021 immutability | Open (B19) |

---

## 5. Stop conditions

- After P019-A: **STOP** — do not implement B1 until authorized.
- Never push/merge/deploy from this plan alone.
- Never connect to Neon or modify `.env`.
- Never activate operational fee schedules or live MOT as part of P019.
