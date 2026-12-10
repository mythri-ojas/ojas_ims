# Database Model Review

OjasIMS-R1-P002. Facts below come from model classes and migration files. No database was queried. No migration was created.

Installed apps with tables of their own: `accounts`, `courses`, `enquiries`, `faculty`, `batches`, `admissions`, plus Django `admin`, `auth`, `contenttypes`, and `sessions`. `finance`, `certificates`, `reports`, `audit`, and `core` have no models and no migrations.

Primary keys are Django `BigAutoField` ids unless noted. `AUTH_USER_MODEL` is `accounts.User`.

## Existing relationships

```mermaid
erDiagram
    User ||--o{ Enquiry : "created_by"
    User ||--o{ Enquiry : "assigned_to"
    User ||--o{ EnquiryFollowUp : "created_by"
    User ||--o{ Faculty : "created_by"
    User ||--o{ Faculty : "updated_by"
    Course ||--o{ Enquiry : course
    Course }o--o{ Faculty : expertise
    Course ||--o{ Batch : schedules
    Faculty ||--o{ Batch : teaches
    User ||--o{ Batch : "created_by"
    User ||--o{ Batch : "updated_by"
    Course ||--o{ Admission : for
    Batch ||--o{ Admission : contains
    Enquiry |o--o{ Admission : "optional"
    User ||--o{ Admission : "created_by"
    User ||--o{ Admission : "updated_by"
    Enquiry ||--o{ EnquiryFollowUp : follow_ups
    User }o--o{ Group : groups
    User }o--o{ Permission : user_permissions
    Group }o--o{ Permission : permissions
```

`Group` and `Permission` are Django auth tables. The application does not seed groups. Enquiry access is a `role` string on `User`, not a row in `auth_permission`.

## Model notes

### accounts.User

Extends `AbstractUser`. Extra columns: `role` (default `RECEPTIONIST`, max length 20) and `phone_number` (blank, max length 15). Username is unique. Email is not unique. `is_active`, `is_staff`, `is_superuser`, `date_joined`, and `last_login` come from Django.

Deletion: enquiry foreign keys use `SET_NULL`, so deleting a user keeps the enquiry and clears created-by or assigned-to.

### courses.Course

`name` unique, `course_code` unique 2-letter (P013/C24), nullable `standard_fee` Decimal(10,2) (P015-B1/C26), `is_active` default true, `created_at`, `updated_at`. Migration `0002_seed_default_courses` inserts seeded names; `0003_course_course_code` backfills PY/JA/FS/SE/SP/MS/TA/CL; `0004_course_standard_fee` adds fee (null, no invented backfill). Enquiries and batches use `on_delete=PROTECT`. Duration/category remain open (B3 remainder).

### faculty.Faculty

P012 catalogue of trainers (not login users). Fields: `name`, `mobile` (Indian mobile validator), optional `alternate_mobile`, `email`, `qualification`, `experience_years`, optional `faculty_type` (Full-time/Part-time/Visiting), `joining_date`, `address`, `remarks`, `is_active`, timestamps, `created_by`/`updated_by` (`SET_NULL`). M2M `courses` with `related_name="faculties"`. No faculty code, salary, bank, or User OneToOne in R1. Migration `faculty.0001_initial`. **P019-B1 / C69:** compensation configs live in `finance.FacultyCompensationAgreement` (not on Faculty).

### batches.Batch

P013 training groups. Fields: unique immutable `batch_number`, `course`/`faculty` FKs (`PROTECT`), `start_date`/`end_date`, `start_time`/`end_time`, optional `max_capacity`, `status` (SCHEDULED/ONGOING/COMPLETED/CANCELLED), `remarks`, timestamps, `created_by`/`updated_by`. Migration `batches.0001_initial`.

### admissions.Admission

P014 enrolments + P015-B1 snapshot. Fields: unique immutable `admission_number` (`ADM-YYYY-####`), `student_name`, `mobile`, optional `email`/`qualification`, `course`/`batch` FKs (`PROTECT`), optional `enquiry` FK (`PROTECT`, unique when set), `admission_date`, `agreed_fee` (Decimal ≥ 0), nullable `standard_fee_at_admission`, `status` (ACTIVE/CANCELLED), `remarks`, timestamps, `created_by`/`updated_by`. Migrations `admissions.0001_initial`, `0002_admission_standard_fee_at_admission_and_more`.

### finance.Payment

P015-B1/B2/B2F/B4 collections. Fields: unique immutable `payment_number` (`PAY-YYYY-####`+), `admission` FK (`PROTECT`), nullable `batch_at_payment` FK to Batch (`PROTECT`, C28), `amount` Decimal, `payment_date`, `mode` (Cash/UPI/Bank Transfer/Card), optional `external_reference`, `status` (POSTED/REVERSED), `remarks`, `collected_by` (`SET_NULL`), optional unique `idempotency_key`, `reversed_by` (`PROTECT` null), `reversed_at`, `reversal_reason`, timestamps. No staff delete. Migrations `finance.0001_initial`, `0002_payment_batch_at_payment`, `0004_payment_reversal_metadata`. Constraint ties REVERSED rows to actor/timestamp/reason and POSTED rows to empty reversal metadata. Application `save()` freezes original facts and terminal reversal metadata; DB-level immutability deferred to **P021 / B19**.

### finance.ReceiptSequence / finance.Receipt

P016-B1A / C31 + **P016-B2A** + **P016-B3** presentation + **P016-B4** auto-VOID. `ReceiptSequence` key `MOT`, prefix `MOT`, `next_number` starts **20270**, never reset. `Receipt` OneToOne `Payment` (`PROTECT`), unique `receipt_number` (`MOT`+integer, unbounded width), status ISSUED/VOID, issuance actor/timestamp, immutable financial/identity snapshots, void metadata (`voided_by`/`voided_at`/`void_reason`). Migration `finance.0005_receipt_mot_numbering` (seeds sequence; no historical receipt backfill). **No new B2/B3/B4 schema.** Contact address/phone/email/website frozen by `receipt-v1` branding config (gap documented in C32 — not Receipt columns). App `save()` freezes issued face; controlled `_allow_official_void_transition` for ISSUED→VOID only via `void_official_receipt`; VOID terminal; admin no add/delete. Auto-issue via `record_payment` when cutover active (default off). Reverse locks admission→payment→receipt; sequence untouched.

**P017-B1:** Outstanding listing reuses `Admission` + annotated POSTED `Payment` totals (no schedule models).

**P017-B2.1 / B2.1A (accepted):** `finance.FeeSchedule` + `finance.FeeInstallment` via additive migration `finance.0006_fee_schedule_foundation`. Versioned schedule headers with DRAFT/ACTIVE/SUPERSEDED/CANCELLED lifecycle; independent `review_required` metadata; baseline snapshots + optional `baseline_last_payment` FK; installment lines with amount ≥ 0.01, due_date (past allowed), unique sequence per schedule, Meta ordering `due_date, sequence, id`. Partial unique one ACTIVE schedule per admission (DB-enforced). All financial FKs **PROTECT**. No paid/outstanding mutable fields on installments. No historical backfill. Django admin read-only diagnostic only. B19/P021 raw-SQL/`QuerySet.update` immutability still open.

**P017-B2.2:** No schema change. Draft create/revise services use existing models only; activation fail-closed until B2.4.

**P017-B2.3 / B2.3A (accepted):** Additive `finance.0007_fee_schedule_baseline_and_payment_allocation`. `FeeScheduleBaselinePayment` (unique schedule+payment; PROTECT; captured_at/by; no duplicate amount field). `PaymentAllocation` (payment+installment PROTECT; amount Decimal(10,2); ACTIVE/REVERSED with reversal metadata check; unique payment+installment). No redundant schedule/admission FKs on allocation. No historical baseline/allocation backfill. Admin read-only. Authoritative money remains Admission.agreed_fee − POSTED payments. Unique `(payment, installment)` is one-pass FIFO compatible; future redistribution (Option B) needs approved event/uniqueness redesign.

**P017-B2.4:** Additive `finance.0008_fee_schedule_review_event_and_activation_snapshots`. `FeeScheduleReviewEvent` (unique `source_event_key`; OPEN/RESOLVED; source payment or fee-change FK; financial before/after Decimal fields; replacement schedule FK). `FeeSchedule` gains activation snapshot trio + `draft_basis_max_payment_id`. No fabricated historical review/activation backfill. Admin read-only for review events.

**P017-B2.5 / B2.5A (C39):** Additive `finance.0009_fee_schedule_draft_basis_watermarks`. Nullable `draft_basis_max_fee_change_request_id` + `draft_basis_max_review_event_id`; `draft_basis_max_payment_id` help text clarified as any-status payment frontier. No installment paid/remaining/status/aging columns (dynamic only). Legacy NULL watermarks fail closed in `draft_is_stale`. No fabricated historical watermark backfill.

**P017-B2A (C40):** No new migration. Fresh + sequential upgrade verification of `0006–0009` confirms additive schema, empty new tables on upgrade, and legacy NULL watermark fail-closed behavior. Evidence: `docs/verification/p017-b2a/`.

**P017-B3.1 / B3.1A ACCEPTED (C41):** Additive `finance.0010_fee_followup_foundation`. Models: `FeeFollowUp`, `FeeFollowUpInteraction`, `FeeFollowUpAssignmentHistory`, `FeeFollowUpClosureRequest`, `FeeFollowUpReopenReview`, `FeeFollowUpSequence`. Conditional unique one-OPEN-per-admission and one-PENDING-closure-per-follow-up. No mutable financial balances on follow-up rows. No historical follow-up backfill. Admin read-only. Evidence: `docs/verification/p017-b3-1/`.

**P017-B3.2 / B3.2A ACCEPTED (C42):** Additive `finance.0011_fee_followup_change_event` — `FeeFollowUpChangeEvent` (append-only metadata evidence; FC03). Migration upgrade preserves financial + follow-up counts; zero fabricated change events. Evidence: `docs/verification/p017-b3-2/`.

**P017-B3.3 / B3.3A (C43):** Additive `finance.0012_fee_followup_promise_baseline_and_corrections` — `FeeFollowUpPaymentPromise` (CURRENT/REPLACED/CANCELLED), `FeeFollowUpPromiseBaselinePayment`, `FeeFollowUpInteractionCorrection`, `FeeFollowUpInteraction.idempotency_key`. No historical promise/baseline backfill. Fulfillment remains calculated. Evidence: `docs/verification/p017-b3-3/`.

**P017-B3.4 / B3.4A (C44):** Additive `finance.0013_fee_followup_closure_reopen_lifecycle` — extends existing follow-up models only (22 fields; 0 CreateModel; 0 data migration). Closure snapshots + automatic source/actor; closure request WITHDRAWN/SUPERSEDED_BY_SETTLEMENT; promise `ENDED_BY_FOLLOWUP_CLOSURE` evidence; reopen `resolution_type` (max_length 48) + automatic settlement actor/source. Legacy CLOSED without snapshots preserved (CL22). No financial event ledger. Evidence: `docs/verification/p017-b3-4/`.

**P017-B3.5 / C45 + B3A / C46:** No schema change. Workspace presentation/query helpers only; `0013` remains latest approved finance migration; no `0014`; no stored missed-promise flag. Accepted under consolidated B3A.

**P017 deferred:** operational activate; B3.5 workspace/tabs; dashboard dues KPIs (B4). B19/P021 raw-SQL/`QuerySet.update` immutability remains open.

### finance.FeeChangeRequest

P015-B3 / C29 post-payment agreed-fee change audit. Fields: `admission` FK (`PROTECT`), `original_agreed_fee` / `proposed_agreed_fee` Decimal(10,2) ≥ 0, required `reason`, `status` (PENDING/APPROVED/REJECTED), `requested_by` (`PROTECT`), `requested_at`, nullable `reviewed_by` (`PROTECT`), `reviewed_at`, `review_remarks`. Partial unique one PENDING per admission; non-negative fee check. Terminal rows immutable via model `save()`. Migration `finance.0003_fee_change_request`. Django admin add/delete disabled; fields readonly.

### enquiries.Enquiry

| Column | Constraint |
| --- | --- |
| `enquiry_code` | Unique, not editable, max length 20. Set in `save()` from `Max()` of codes for the current year. |
| `candidate_name` | Required, max length 150. |
| `mobile` | Max length 10. Python validator for `^[6-9]\d{9}$`. Indexed. Not unique. The validator runs on `full_clean()`, which forms call. The database has no check constraint. |
| `course` | Foreign key, `PROTECT`. |
| `source` | Default Walk-in. |
| `status` | Default New. Indexed. |
| `remarks` | Blank allowed. |
| `next_follow_up_at` | Null allowed. Indexed. |
| `next_follow_up_action` | Blank allowed. |
| `created_by`, `assigned_to` | Null allowed, `SET_NULL`. |
| `created_at`, `updated_at` | Automatic. |

Composite index on `(status, next_follow_up_at)`. There is no `updated_by`. There is no one-to-one or many-to-many on this model.

### enquiries.EnquiryFollowUp

Foreign key to enquiry with `CASCADE`. Required remarks. `status_after` required. Next follow-up nullable. `created_by` nullable, `SET_NULL`. `created_at` only. Deleting an enquiry deletes its follow-up rows. The staff UI does not expose a delete action. Django admin can still delete.

## Integrity gaps in the current schema

| Risk | Observation |
| --- | --- |
| Duplicate enquiries | Same mobile and name can be saved many times. Index only. Decision B16. |
| Duplicate students | No separate Student table; identity fields live on Admission (C25). |
| Duplicate admission or receipt numbers | Admission numbers unique (C25). Receipt MOT unique (C31); sequence+OneToOne guards. |
| Concurrent enquiry codes | Two saves can read the same `Max()` and one insert will hit the unique constraint. There is no retry. |
| Historical fees | `Admission.agreed_fee` + `standard_fee_at_admission` (C25/C26). `finance.Payment` live (C26/C27). Post-payment fee changes via `FeeChangeRequest` only (C29). Amounts are `DecimalField`. |
| Batch capacity | Optional `max_capacity` on Batch; P014 hard-blocks ACTIVE admissions at capacity. Scheduling conflicts still open. |
| Referential integrity | Course deletion is protected. User deletion nulls enquiry actors. Follow-ups cascade with the enquiry. |
| Audit | No audit table. `created_by` on enquiry and follow-up is the only actor stamp. |

`Enquiry.save()` does not call `full_clean()`. A path that saves an enquiry without a form can store a mobile the validator would reject.

## Proposed future relationships

This diagram is a recommendation from the prototype’s collections. It is not an approved schema and it is not in the database.

```mermaid
erDiagram
    Course ||--o{ Batch : schedules
    Faculty ||--o{ Batch : teaches
    Enquiry |o--o| Admission : "optional conversion"
    Course ||--o{ Admission : for
    Batch ||--o{ Admission : contains
    Admission ||--o{ Payment : collects
    Payment ||--|| Receipt : issues
    Expense ||--o{ SalaryAllocation : splits
    Faculty ||--o{ SalaryAllocation : paid
    Batch ||--o{ SalaryAllocation : "share of"
    User ||--o{ AuditEvent : actor
```

Placement if this is later approved:

- `Faculty` and compensation terms in a new `faculty` app.
- Admission, and a student profile if needed, in `admissions`.
- `Payment`, `Receipt`, `Expense`, and `SalaryAllocation` in `finance`.
- `AuditEvent` in `audit`.
- Institute legal text in `core`, not on these transactional tables.

Batch numbers follow C24/B5. Admission numbers follow C25/B7. Do not generate receipt numbers until B6 is decided. Do not copy the prototype’s JavaScript formulas into the database.

## P018 expense schema

**P018-B1 / B1A ACCEPTED (C50–C51):** `finance.ExpenseCategory` via additive `finance.0014_expense_category` — name (CI unique), optional unique code, description, `is_active`, actor FKs, timestamps. No seeds. Soft deactivate only. No Expense transaction models.

**P018-CF / C54 implemented:** `core.Centre` (`0001_centre`) + `core.UserCentreMembership` (`0002_user_centre_membership`). No financial backfill.

**P018-B2 / B2A ACCEPTED (C56):** Additive `finance.0015_expense_creation_foundation`. **`ExpenseSequence`**, **`Expense`**, **`ExpenseAttachment`** — as in B2A evidence `docs/verification/p018-b2a/`.

**P018-B3 / B3A ACCEPTED (C58):** Additive `finance.0016_expense_approval_foundation`. **`Expense`** — denorm `approved_*`, `rejected_*`, `cancelled_*`, `submission_version`; full approval lifecycle. **`ExpenseApprovalHistory`** — append-only events (SUBMIT/WITHDRAW/APPROVE/REJECT/REOPEN/CANCEL), snapshots, unique idempotency key. Evidence: `docs/verification/p018-b3a/`.

**P018-B4 / B4A ACCEPTED (C60):** Additive `finance.0017_expense_payment_foundation`. **`ExpensePaymentSequence`** — annual `EXPPAY-YYYY-####` allocator. **`ExpensePayment`** — POSTED/REVERSED; modes CASH/UPI/BANK_TRANSFER/CARD; retrospective flag; Director reversal metadata; no FK to student `Payment`. **`ExpenseAttachment.expense_payment`** optional FK. Derived payment classification not persisted. Evidence: `docs/verification/p018-b4a/`.

**P018-B5 / B5A ACCEPTED (C62):** Additive `finance.0018_recurring_expense_foundation`. **`RecurringExpenseSequence`** — annual `REC-YYYY-####`. **`RecurringExpense`** — centre-scoped planning template (FIXED/VARIABLE; frequencies; ACTIVE/PAUSED/RETIRED). **`RecurringExpenseOccurrence`** — stable period identity; PENDING/GENERATED/SKIPPED; OneToOne generated `Expense`. **`RecurringExpenseChangeHistory`** — append-only lifecycle/config. Expected amounts are estimates only. Evidence: `docs/verification/p018-b5a/`. Latest approved finance migration: **`0018`**.

**P018-B6 / B6A ACCEPTED (C64):** Read-only reporting on existing Expense / ExpensePayment / Recurring models. **No new tables, summary caches, or migrations.** Metrics defined in `docs/EXPENSE_REPORTING_METRIC_DICTIONARY.md`. Evidence: `docs/verification/p018-b6a/`. Schema remains **`finance.0018`**.

**P018-B7 / B7A ACCEPTED (C66):** Dashboard expense overview is read-only assembly over B6 helpers. **No new tables or migrations.** Evidence: `docs/verification/p018-b7a/`. Schema remains **`finance.0018`**.

**P018-BA ACCEPTED (C67):** Consolidated model inventory confirmed — Centre + membership (`core.0001`/`0002`); ExpenseCategory (`0014`); Expense/Sequence/Attachment (`0015`); ApprovalHistory (`0016`); ExpensePayment/Sequence (`0017`); RecurringExpense/Occurrence/Sequence/ChangeHistory (`0018`). No BA migration. Evidence: `docs/verification/p018-ba/`.

**P019-B1 / B1A ACCEPTED (C69–C70):** Additive `finance.0019_faculty_compensation_agreement_foundation`. **`FacultyCompensationAgreementSequence`** (`FCA-YYYY-####`). **`FacultyCompensationAgreement`** — centre/faculty/course-scoped FIXED or PERCENT_COLLECTIONS configuration (DRAFT/ACTIVE/SUPERSEDED/CANCELLED); not an obligation. **`FacultyCompensationAgreementChangeHistory`** — append-only. Entitlement/payout models remain proposed. Evidence: `docs/verification/p019-b1a/`. Latest finance migration: **`0019`**.

**P021-BA (C111):** Latest approved finance migration remains **`finance.0023`** (B4 ExpensePayment immutability). No BA migration. F-FIN-01 residual (QuerySet.update / raw SQL / privileged DBA) remains documented — model `save()` guards are not a complete DB-level immutability claim. F-PG-01 PostgreSQL concurrency verification remains OPEN.
