# Decision Log

Entries are one of: **Confirmed** (already in the product or explicitly set by the Release 1 foundation task), **Proposed** (recommended, not built), or **Pending** (do not implement until approved).

## Confirmed

| ID | Decision |
| --- | --- |
| C1 | OjasIMS stays a Django template monolith. No SPA framework, Tailwind, or Django REST Framework unless a later decision says so. |
| C2 | Django remains on the 5.2 pin in `requirements/base.txt` (5.2.17). Do not upgrade for its own sake. |
| C3 | `accounts.User` remains `AUTH_USER_MODEL`. Existing migrations stay. Databases are not reset. |
| C4 | Roles in the user model: Administrator, Manager, Finance, Counsellor, Coordinator, Director, Receptionist. Default role is Receptionist. |
| C5 | Enquiry permissions in `common/permissions.py` are the current rule: Finance can view and cannot create or edit; only Admin, Manager, and Director may set Converted or Closed. |
| C6 | The prototype is a reference. `localStorage`, demo rows, and client-side totals are not production logic. |
| C7 | Design tokens, type scale, and logo rules in `DESIGN_SYSTEM.md` are the visual standard for future UI. The prototype indigo theme is not the standard. |
| C8 | Money is decimal, server-side, and historically preserved once finance exists. Collections minus faculty payments are not automatically “profit”. |
| C9 | Tests for new work use `config.settings.test` through pytest. |
| C10 | Feature work stops at the approved item. Commits, pushes, and deploys happen only when the user asks. |
| C11 | P002 confirmed `config.settings.test` uses SQLite `:memory:` with no database host. The 25 November 2026 run of `manage.py test --settings=config.settings.test` passed 30 tests and destroyed that database. |
| C12 | P002 confirmed `makemigrations --check --dry-run --settings=config.settings.test` printed “No changes detected”. Model files and migration files match. |
| C13 | Approved primary colors remain Midnight Navy `#071B36` and Ocean Teal `#167D83`. Indigo `#3156d5` appears only as a prototype color that must not be copied. |
| C14 | P003 loaded the global design system from the base layout. The stylesheet name is `static/css/design-tokens.css`. The logo file on disk is `static/images/branding/mythri-ojas-logo.jpg`. It was not edited or placed in the UI. Text links use `#11666D` because it has stronger contrast than the primary teal. Brand green is not used for text. |
| C15 | P004 builds the shell on the existing base layout. Sidebar widths are 256px and 76px. The topbar is 64px. Below 992px the same sidebar is a Bootstrap offcanvas; 768px was not used because the offcanvas fit at the tested widths. `localStorage` key `ojasims.ui.sidebarCollapsed` stores only `1` or `0`. `static/js/` was added because the repository had no shared JavaScript directory. Navigation text uses Inter, as this task required; the earlier type table had listed Plus Jakarta Sans for navigation. The branch label is Anantapuramu because this task required that label. B1 remains open for other surfaces. The shell does not add role-based link hiding. Breadcrumbs come from the known named routes and `{% block breadcrumbs %}`, not from the raw URL path. Bootstrap’s `offcanvas-lg` rule forces a transparent background and automatic height, so `base.css` overrides those two declarations. The logo slot is empty. |
| C16 | P005 centralizes branding in `common/branding.py` and `templates/includes/branding.html` without a settings change or new app. The shell uses the 256×256 derivative `mythri-ojas-logo-256.jpg`; the original 2000×2000 JPEG is preserved. Collapsed sidebar uses product initials **OJ**, not a cropped company mark. Favicon is the documented SVG product mark `ojasims-favicon.svg`. Logo `error` handling lives in `app-shell.js`. Login redesign stays for P006. B1 centre spelling stays Anantapuramu in the shell. |
| C17 | P006 adds `templates/layouts/auth_base.html`, `static/css/auth.css`, and `static/js/auth.js` for the unauthenticated login page only. Login keeps Django’s built-in auth URLs and `AuthenticationForm` field names. Split layout starts at 992px to match the shell breakpoint. Invalid credentials show Django’s existing generic error text in an accessible alert; the custom example wording was not substituted so auth messaging stays stock. Password reset, Remember Me, registration, and MFA stay out of the UI (see M6). |
| C18 | P007 Operations Dashboard KPI rules: New Enquiries means status `NEW`, not “created today”. Enquiry Follow-ups means open enquiries with `next_follow_up_at` due today or earlier, excluding Converted/Closed/Not Interested, counted once per enquiry. Admissions, ongoing batches, dues follow-ups, action centre, and today’s collections remain unavailable until those modules exist; they show an em dash, not a fake zero. Preferred timings are not invented while B2 is open. Dashboard access stays login-only. Details: `docs/DASHBOARD_SPECIFICATION.md`. |
| C19 | P008 New Enquiry enhancement reuses the existing modal POST workflow, `EnquiryForm`, and single-course FK. Prototype multi-course, preferred timings, email, qualification, alternate contact, college, and location are documented only and not added. Duplicate mobiles remain allowed (B16 still open). Details: `docs/ENQUIRY_MANAGEMENT_SPECIFICATION.md`. |
| C20 | P009 listing summary cards are overall counts: Total, New (`NEW`), Interested, and Follow-up **status**. Follow-up status is not equivalent to P007 overdue follow-ups. Date filtering uses inclusive `created_at` local dates. Course filter includes inactive courses for historical rows. Preferred timing filter stays deferred under B2. Default page size is 20 with allowlist 10/20/50. |
| C21 | P010 follow-up workspace: outstanding items use `Enquiry.next_follow_up_at` (one per enquiry). Summary cards Today/Overdue/Upcoming use local calendar-date buckets. Dashboard KPI and `category=due` keep the P007 datetime rule (`<= now`). History rows are completed interactions only. Rescheduling overwrites the enquiry schedule and keeps history. No new sidebar item, statuses, models, or migrations. |
| C22 | P011 Course Master uses existing `Course` fields only (`name`, `is_active`, timestamps). No fee/code/duration/category columns (B3). Sidebar gains a **Courses** link (approved). View/manage roles mirror enquiry view/manage. No permanent delete. Inactive courses stay out of new enquiry selects and remain in historical filters. |
| C23 | P012 Faculty Master: new `apps.faculty` with `Faculty` model (no faculty code in R1; optional Full-time/Part-time/Visiting type; simple M2M to `Course`; no User login FK; `created_by`/`updated_by` set server-side). View roles match enquiry/course view; manage limited to Admin, Manager, Coordinator, Director. Sidebar **Faculty** link approved. No salary/payment fields (P019). B4 location resolved to `faculty` app; B4 compensation scheme remains open. |
| C24 | P013 Batch Management: `Batch` in `apps.batches` with FKs to Course/Faculty (`PROTECT`). Narrow B3: required unique `Course.course_code` (2 letters); seed codes PY/JA/FS/SE/SP/MS/TA/CL. B5 numbers `{FacultyLetter}{Code}{DDMMYY}{TimeToken}` immutable; collisions `-02`, `-03`… Statuses SCHEDULED/ONGOING/COMPLETED/CANCELLED with manual transitions; cancel Admin/Manager/Director. Optional `max_capacity`; required start/end date and time. No conflict blocking, training mode, fees, or admissions. Sidebar **Batches**; dashboard Ongoing Batches uses `status=ONGOING`. |
| C25 | P014 Admission Management (narrow): `Admission` in `apps.admissions` with student fields on the row (no separate Student). Numbers `ADM-YYYY-####` immutable server-side. Direct admission allowed; optional enquiry FK with unique link; conversion sets enquiry `CONVERTED` atomically. Batch must be SCHEDULED/ONGOING; course matches batch; hard capacity block when `max_capacity` set. `agreed_fee` Decimal required; no Course standard fee; no Payment/receipt (B6/B8 deferred). Status ACTIVE/CANCELLED; cancel Director only. Manage roles match Faculty/Batch; view matches enquiry view. Dashboard Total Admissions = ACTIVE count; Latest Admissions live. |
| C26 | P015-B1 payment core: nullable `Course.standard_fee` (Decimal 10,2; Admin/Director only; no invented backfill). `Admission.standard_fee_at_admission` snapshot on create only (null preserved for existing rows). `finance.Payment` with `PAY-YYYY-####` (min 4-digit padding; continues past 9999), PROTECT to Admission, modes Cash/UPI/Bank Transfer/Card, non-cash reference required, POSTED default, REVERSED status reserved (no reverse UI). Collect Payment for Admin/Director/Finance (Accountant = existing `FINANCE`). Outstanding blocks overpay; payment date = today only until backdating approved. Temporary safeguards: lock `agreed_fee` after any payment; block cancel when payment history exists. Receipts/MOT (B6), fee-change UI (B8), initial payment on admission create, and dashboard collections deferred. |
| C27 | P015-B2 initial payment + dashboard collections: optional initial payment on New Admission / conversion only when user has both admission-manage and payment-collect (Admin/Director). Reuses `record_payment`; no zero-value payments; atomic create+payment+enquiry conversion. Dashboard Today’s Collections (cash = Cash; online = UPI+Bank+Card; total = cash+online) from POSTED rows filtered by `payment_date` (local today). Latest Admissions shows derived payment status for payment-view roles. Batch-wise totals originally grouped by current `admission.batch` until C28. No B8/reversal/refund/MOT. |
| C28 | P015-B2F historical collection attribution: nullable `Payment.batch_at_payment` FK to Batch (`PROTECT`). New payments snapshot locked admission batch inside `record_payment`. Existing rows remain NULL (unknown) — no inferred backfill from current admission batch. Dashboard batch-wise uses snapshot; unallocated row for NULL; attributed + unallocated = total. Application freeze of snapshot on save; admin readonly. Batch transfer still allowed; prior payments keep old attribution. B18 closed for snapshot architecture; faculty entitlement rules remain open for P019. |
| C29 | P015-B3 / B8 fee-change request & approval (implements OV-003 controls as specified in the P015-B3 task): `finance.FeeChangeRequest` with PENDING/APPROVED/REJECTED only. Counsellor submits after payment history; Admin/Director approve or reject. No Manager/Finance approval. No self-approval. One PENDING per admission (partial unique). Mandatory reason; mandatory rejection remarks. Proposed fee ≥ net paid; no cancelled / unchanged / negative. Pending does not mutate `agreed_fee` or payments. Approval uses admission-first `select_for_update`, revalidates stale original fee and net paid, applies fee only via `apply_agreed_fee_from_approval`. Pre-payment direct fee edit unchanged. FeeChangeRequest rows are the durable audit record (audit app remains empty). No new top-level sidebar item. Accepted under P015-B3A. |
| C30 | P015-B4 controlled payment reversal: Director-only full POSTED→REVERSED transition via `reverse_payment`. Mandatory `reversal_reason`; `reversed_by`/`reversed_at` captured server-side. Original amount, identifiers, mode, date, remarks, collected_by, `batch_at_payment`, and idempotency key frozen. No partial reverse, restore, auto-refund, or auto replacement payment. Valid collections remain POSTED-only (C27 preserved). Dashboard adds distinct gross recorded (by payment_date), reversal adjustments (by reversed_at local day), and net recorded activity; adjustments attributed to payment-time batch / unallocated. Cancel-after-history and post-payment fee-edit locks unchanged when only REVERSED rows remain. Refunds and MOT receipt void policy remain deferred (B6 / P016). Accepted under P015-B4A. |
| C31 | P016 receipt business rules (approved for implementation): Format `MOT` + continuing positive integer (Option A). First OjasIMS official receipt **MOT20270** (then 20271…). **Never reset**. Automatic issuance for eligible **new** payments only (**P016-B2A** cutover-gated). On payment reverse, associated receipt marked **VOID** automatically (**P016-B4/B4A accepted**). Paper size **A5**. No legacy/backfill issuance. Print/download: Director, Admin, Finance (Accountant). OV-002 structured format **not** selected for R1. Keep `PAY-…` distinct from MOT. **B6** business rule approved; external paper/register collision verification and live cutover remain separate prerequisites before allocating live MOT numbers. Foundation **P016-B1A**; auto-issue **P016-B2A**; A5/PDF **P016-B3/B3A**; auto-VOID **P016-B4/B4A**. `RECEIPT_VOID_INTEGRATION_READY` default True after B4A; live issuance still requires ENABLED + EXTERNAL_REGISTER_VERIFIED. |
| C32 | P016-B3 approved fee-receipt face contact block (Student Copy only; not a GST tax invoice): Mythri Ojas Technologies Private Limited; address **1st Floor, Raghuveera Towers, Kamalanagar, Ananthapur** (receipt locality spelling Ananthapur — do not retarget shell Anantapuramu); phone **78991 83931**; email **info@mythriojas.com**; website **https://mythriojas.com**. Omit GSTIN/CIN/PAN and signature images. Contact lines frozen by `receipt-v1` branding config (not yet columns on Receipt). Statutory registered-office/CIN disclosure verification remains a production prerequisite. Accepted with P016-B3A. |

## Proposed (do not implement until a task approves them)

| ID | Proposal |
| --- | --- |
| P016-REC-A | Superseded by **C31** for numbering/issuance/void/print/A5/legacy. Remaining open: B11 GST lines, contact/signatory assets, external MOT register cutover, PDF library choice. |
| P1 | Done in P003 as `static/css/design-tokens.css`, not `tokens.css`. |
| P2 | Done in P003. Inter and Plus Jakarta Sans variable WOFF2 files and OFL licenses are under `static/fonts/`. |
| P3 | Done in P005: original path kept; UI serves the documented 256px derivative. |
| P9 | Done in P005: `common/__init__.py` added when branding constants were placed in `common/`. |
| P4 | Add `services` functions per app when a use case writes more than one model. Keep enquiry follow-up’s atomic block as the pattern. |
| P5 | Extend `role_required` to dashboard and future modules instead of login-only views. |
| P6 | Replace `Max()` enquiry codes with a concurrency-safe generator before volume increases. Needs a migration plan. |
| P7 | Correct `README.md` so it matches `build.sh` (migrate does run) and the enquiry module. |
| P8 | Vendor Bootstrap and Bootstrap Icons later if CDN dependence becomes unacceptable. Not required for the first layout task. |
| P10 | Done in P012 as `apps.faculty` (C23). Do not store faculty as free text on batches (P013). |
| P11 | Keep a future student profile inside `admissions`. Do not add a students app unless one person must own several admissions. |
| P12 | Put institute legal and receipt identity in `core` when those fields are approved. Keep the logo and tokens in static files. |
| P13 | Put expenses, payments, receipts, and faculty payout rows in `finance`. Reports read them. |
| P14 | Done in P015-B1 as C26 for course fee, snapshot, Payment model, and outstanding calculations. MOT receipts remain deferred (B6/P016). |
| P15 | Done in P015-B1 as C26: internal `PAY-YYYY-####`. |
| P16 | Done in P015-B3 as C29 (FeeChangeRequest UI + approval). Temporary direct-edit lock after payment remains. |
| P17 | Done in P015-B1 as C26: overpayment rejected under admission lock. |
| P18 | Done in P015-B1 as C26 for payment collection: Accountant duties use existing `FINANCE`. Broader B15 role renaming remains open. |

## Pending business decisions

| ID | Question | Why it blocks work |
| --- | --- | --- |
| B1 | Centre name spelling and git branch: task says Anantapuramu; README and prototype say Ananthapur. No branch named Anantapuramu exists. Current branch is `feature_1`. | Branding string and branch policy. |
| B2 | Enquiry shape. Django stores one course. The prototype stores several courses, preferred timings, qualification, and email. | Changing the model is a migration and a screen change. |
| B3 | Course **code** (C24) and nullable **standard_fee** (C26) added. Duration and category remain open. Agreed-vs-standard discount/premium limits not set. | Duration/category and fee-policy limits still open. |
| B4 | Faculty **location** resolved by C23 (`apps.faculty`). Compensation scheme (fixed amount, percentage, or both) remains open for P019. | Still blocks salary/revenue-share implementation. |
| B5 | Resolved by C24 for Release 1 batch numbers (server-side, immutable, collision suffixes). Prototype browser formula is not used. | — |
| B6 | **Resolved by C31** for business numbering rules: `MOT`+integer, start next **20270**, never reset. External receipt-register / paper-book collision verification remains a production cutover prerequisite (not proven by empty app DBs). OV-002 rejected for R1. | External collision confirmation still required before live MOT allocation. |
| B7 | Number format and direct admission resolved by C25 (`ADM-YYYY-####`; direct allowed). | — |
| B8 | Resolved by **C29 / P015-B3** and accepted under **P015-B3A**: Counsellor requests; Admin/Director approve/reject; `FeeChangeRequest` is the audit record. Direct post-payment edits remain blocked. | — |
| B9 | Resolved by C25: cancel sets status `CANCELLED`; Director only (no hard delete). | — |
| B10 | What “profit” or contribution includes. Prototype gain is period receipts minus faculty salary payments, and its own README says that is not net profit. | Blocks revenue labels. |
| B11 | GSTIN, tax rates, and legal lines on receipts. Prototype refuses to invent them. | Blocks tax invoices. |
| B12 | Whether certificates are in Release 1, and their data. | Empty `certificates` app stays unused. |
| B13 | Whether the operations dashboard and the revenue dashboard are two pages, matching the prototype, or one page. | Blocks dashboard IA. |
| B14 | Resolved by the file now present: `static/images/branding/mythri-ojas-logo.jpg`. P003 did not rename or edit it. | Use this path for the later logo placement task. |
| B15 | Role names. Accountant payment collection uses existing `FINANCE` (C26). Lab Coordinator and Faculty labels, and any rename of Finance→Accountant, remain open. | Still blocks role rename / new role choices. |
| B16 | Whether the same mobile may have several open enquiries. The database allows it. | Blocks any uniqueness rule on enquiry mobile. |
| B17 | Optional `max_capacity` on Batch (C24). P014 hard-blocks new ACTIVE admissions at capacity. Scheduling conflict rules remain open. | Conflict blocking still open. |
| B18 | Resolved by **C28 / P015-B2F** for payment-time batch snapshot architecture. Pre-B2F rows stay unknown (NULL). Faculty compensation formulas and attribution-correction UI remain open for later tasks. | — |
| B19 | **P021 security review dependency:** application-level freeze of `batch_at_payment` is verified; direct SQL / privileged `QuerySet.update` can still rewrite snapshots. Decide whether DB privileges, triggers, or audit guards are required before production. | Blocks claiming database-level financial immutability. |

## Conflicts between prototype and Django

| Topic | Django now | Prototype |
| --- | --- | --- |
| Storage | PostgreSQL via `DATABASE_URL` | `localStorage` key usage in `js/storage.js` |
| Auth | Session login and roles | Hardcoded display user, no login |
| Courses | Eight seeded names, no fees | Five courses with demo fees |
| Enquiry | One course, no email or qualification | Multi-course, timings, qualification, email |
| Conversion | Creates `Admission` + sets `CONVERTED` (C25) | Creates an admission in the browser |
| Payments | `finance.Payment` + Collect Payment + optional initial payment (C26/C27) | Cash, online, and split payments |
| Theme | Early navy/Arial shell | Indigo sidebar and buttons |
| Brand | Logo file unused | CSS square “brand”, not the company logo |

Do not resolve these by copying the prototype.
