# Feature Gap Analysis

OjasIMS-R1-P002. Comparison of `docs/reference/frontend_v2/` with the Django project on `feature_1`. Status words are limited to: Implemented, Partially Implemented, Not Implemented, Scaffold Only, Requires Verification, Requires Business Approval.

A screen is not complete because a URL or an empty model file exists.

## Prototype inventory

| Kind | Path | Role |
| --- | --- | --- |
| Shell | `index.html` | Sidebar, topbar, toast, script loader. No login. |
| Pages | `pages/dashboard.html`, `enquiry.html`, `enquiry-form.html`, `admissions.html`, `admission-form.html`, `batch-form.html`, `revenue.html` | Markup shells filled by JavaScript. |
| Styles | `css/style.css` | Indigo prototype theme. Not the approved palette. |
| Config and demo data | `js/config.js`, `js/data.js` | Menus, demo courses with fees, three demo enquiries, three demo admissions, three demo payments. |
| Persistence | `js/storage.js` | `localStorage` key `ojasims_dynamic_v1`. Collections: enquiries, admissions, payments, batches, expenses. |
| Calculations | `js/domain.js` | Dues, batch status, batch numbers, `MOT` receipt numbers, receipt rendering. Uses `Number`, not decimal. |
| Screens | `js/dashboard.js`, `enquiry.js`, `admission.js`, `admissions.js`, `batches.js`, `revenue.js`, `ui.js`, `renderer.js`, `app.js` | Interactions and page rendering. |

Demo rows use fictional names and `example.com` addresses. They are not institute records. Do not import them.

## Django surfaces that exist

| Surface | App | What it actually does |
| --- | --- | --- |
| `/accounts/login/` and logout | Django auth | Session login. Bare template. |
| `/` | `core` | Enquiry count and up to 10 overdue follow-ups. Admission and collection figures are `0`. |
| `/enquiries/` and create, edit, detail, follow-up | `enquiries` | Server-side CRUD, filters, pagination, roles, history. |
| `/admissions/` | `admissions` | Static sentence. No records. |
| Admin | `accounts`, `courses`, `enquiries` | User, course, enquiry, follow-up admin. |
| Course model | `courses` | Name and active flag. Seeded names. No fee. |

`batches`, `finance`, `certificates`, `reports`, and `audit` have no models, forms, URLs, or templates.

## Comparison

| Function | Prototype files | Django home | Django today | Status | Missing | Depends on | Pending decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Staff shell, sidebar, topbar | `index.html`, `css/style.css`, `js/app.js` | `templates/layouts`, `includes/sidebar.html`, `topbar.html` | Three links, no breadcrumbs, no offcanvas, no logo | Partially Implemented | Approved tokens, logo, mobile nav, active link | Layout task | Logo filename B14 |
| Login | None | `templates/registration/login.html` | Django login works. Page does not extend the layout or load Bootstrap. | Partially Implemented | Branded login | Layout task | None for behavior |
| Operations dashboard KPIs | `pages/dashboard.html`, `js/dashboard.js`, `js/config.js` | `core.views.dashboard`, `core.dashboard` | P007: Total/New enquiry and follow-up KPIs are live. Admissions, ongoing batches, and dues show unavailable states (not fake zeros). | Partially Implemented | Admission, batch, and due metrics | Batches, admissions, finance | B13 two dashboards or one |
| Latest admissions and period collections | `js/dashboard.js` | `core.dashboard` | P014 Latest Admissions + P015-B2/B2F collections. **P017-B4/B4A** Fee Dues overview + Dues Follow-ups KPI (C47–C48). Batch Action Centre grouping still unavailable. | Partially Implemented | Batch Action Centre | Finance dues | C33, C47–C48, B10 |
| Course-wise enquiries on dashboard | `js/dashboard.js` | `core.dashboard` | P007 lists recent enquiries with one course, contact, and actions. Preferred timings are “Not captured” until B2. | Partially Implemented | Multi-course and preferred timings | Enquiry model if B2 approved | B2 |
| Enquiry list, search, status and course filters | `pages/enquiry.html`, `js/enquiry.js` | `enquiries` + P009 listing | Search, status/course/`created_at` filters, sort allowlist, page sizes 10/20/50, four overall summary cards. Preferred timing and multi-course columns deferred. | Partially Implemented | Preferred timing filter, email/qualification columns, multi-course display | Enquiry model change if those fields are required | B2 |
| New enquiry | `pages/enquiry-form.html`, `js/config.js` | `EnquiryForm` + P008 modal | Sectioned modal create with one course, mobile, source, status, remarks, next follow-up, assignee. Accessible validation presentation. | Partially Implemented | Multi-course, timings, qualification, email, alternate contact, college, location | Migration if B2 adds fields | B2 |
| Follow-up history | `js/enquiry.js`, `js/storage.js` | `EnquiryFollowUp` | Atomic save of action, remarks, status, and next follow-up. | Implemented | — | — | — |
| Follow-up workspace (today / overdue / upcoming) | Prototype embeds follow-ups in enquiry list | `enquiry_followup_list` + `followups.py` (P010) | Dedicated follow-up listing with date-bucket cards, due-now filter matching dashboard KPI, search/filters, enhanced record modal. | Implemented | Separate completion entity; notification reminders | — | B2 timings remain open |
| Mark enquiry converted | `js/storage.js` `createAdmission` | Enquiry status `CONVERTED` | Status can be set by Admin, Manager, or Director. No admission row is created. | Partially Implemented | Admission link and lock against double conversion | Admissions | B2, B7 |
| Course catalogue | `js/config.js` masters | `courses.Course` + P011/P013/P015-B1 | Staff UI; `name`, `course_code`, nullable `standard_fee` (Admin/Director). | Partially Implemented | Category, duration | — | B3 remainder |
| Faculty master | Free-text `facultyName` in `js/admission.js` and `js/batches.js` | `faculty.Faculty` + P012 Faculty Master | Staff list/create/edit/activate; optional type; M2M course expertise; no login accounts; no salary fields. | Partially Implemented | Faculty code (deferred); compensation (P019) | Batches, finance | B4 compensation |
| Batch create and list | `pages/batch-form.html`, `js/batches.js`, `js/domain.js` | `batches.Batch` + P013 | Create/edit, filters, status lifecycle, course/faculty FKs, optional capacity. | Partially Implemented | Conflict rules | — | Scheduling conflicts |
| Batch number | `domain.js` `batchNumber` | `Batch.batch_number` (C24/B5) | Server-side immutable numbers with collision suffixes. | Implemented | — | — | — |
| Admission create and list | `pages/admission-form.html`, `js/admission.js`, `js/admissions.js` | `admissions.Admission` + P014/P015-B1/B2/B3 | Direct + enquiry convert; optional initial payment (Admin/Director); list/detail paid/outstanding/status; capacity hard block; fee-change history. | Partially Implemented | Receipts; dues follow-ups | Finance | B6 |
| Admission number | Prototype `OJA` / `ADM-001` | `Admission.admission_number` (C25/B7) | `ADM-YYYY-####` server-side immutable. | Implemented | — | — | — |
| Direct admission | `pages/admission-form.html`, `js/admission.js` | `admissions` | Direct create with optional initial payment when authorized (C27). | Implemented | — | — | — |
| Enquiry-to-admission | `storage.js` `createAdmission` | `admissions` convert | Creates Admission + CONVERTED atomically; optional initial payment in same transaction (C27). | Implemented | — | — | — |
| Fee-change request/approval | Prototype fee edits | `finance.FeeChangeRequest` (P015-B3 / C29) | Counsellor request; Admin/Director approve/reject; one pending; stale protection. | Implemented | Withdrawal UI; Manager approval (not approved) | Admissions | B8 closed under C29 |
| Initial and later payments | `js/admission.js`, `js/data.js` | `finance.Payment` + Collect Payment + initial on create (P015-B1/B2) | Installments and optional initial payment; Cash/UPI/Bank/Card; `PAY-YYYY-####`. | Partially Implemented | Multi Payment UI; receipts | Admissions | B6 |
| Payment reversal | Prototype edits | `reverse_payment` (P015-B4 / C30) | Director-only full reverse; originals preserved; dashboard gross/adjustments/net. | Implemented (B4A) | Refunds; restore; partial reverse | Finance | Refunds deferred |
| Official MOT receipts | Prototype print | Auto-issue + A5/PDF (P016-B3/B3A / C31) | Cutover-gated; detail/print/PDF accepted. | Partially Implemented | B4 void-on-reverse, live cutover | Finance | cutover, statutory verify |
| Outstanding dues | `domain.js` `paid` / `enriched` | `finance.services` + Fee Dues + schedules/FIFO/recon/dues + follow-up ops | Server Decimal outstanding (C26). **P017 COMPLETE for R1** (C33–**C48**). Activation/MOT still gated. | Partially Implemented | Production cutover gates | Finance | C33–C48 |
| Receipt number and print | Prototype browser MOT | Server MOT20270+ + ReportLab PDF + auto-VOID on reverse | A5 Student Copy; B4/B4A VOID in reverse TX. | Implemented (dev) | Live cutover / UAT | Finance | cutover |
| Expenses | `js/revenue.js`, `storage.js` | `finance` | **P018-B1/B1A ACCEPTED (C50–C51)** category master. **P018-CF-A (C52)** centre architecture proposed (not implemented). Expense transactions still not implemented. | Partially Implemented | CF-B1+ then P018-B2 | Finance | C49–C52, B10 |
| Faculty salary allocation | `js/revenue.js` | None (P019-A / C68 architecture only) | Prototype posts Faculty Salary as expenses with `batchAllocations`. Django architecture: separate finance-domain agreements/entitlements/payouts (not Expense). Batch contribution ≠ profit. | Architecture Approved | P019-B1+ implementation | Faculty, batches, finance | C68; B10 remainder |
| Revenue dashboard | `pages/revenue.html`, `js/revenue.js` | None | Not routed. | Not Implemented | Read models for the date filters described in the prototype README | Finance data | B10, B13 |
| User administration | None | `accounts` admin | Django admin edits role and phone. No in-app user screen. | Partially Implemented | In-app user UI | Approved permission matrix | B15 |
| Roles for Accountant, Lab Coordinator, Faculty | None | `accounts.User.Role` | Finance, Coordinator, and six other roles exist. Accountant, Lab Coordinator, and Faculty do not. | Requires Business Approval | Mapping onto current roles or new choices | Do not add roles yet | B15 |
| Audit trail | None | `audit` | Empty app. Enquiry saves are not audited. | Scaffold Only | Event model and writers | Defined events | — |
| Certificates | Not in the prototype navigation | `certificates` | Empty app. | Scaffold Only | Specification | Approval | B12 |
| Automated tests for the above | Prototype has none | `apps/enquiries/tests` | 30 enquiry tests passed in P002. No tests for unimplemented modules. | Partially Implemented | Tests with each future feature | — | — |

## Calculation rules that must stay on the server

Observed in the prototype and not approved as Django rules:

- Due = agreed fee minus the sum of payments whose status is `successful`.
- Batch status is Upcoming, Ongoing, or Closed by comparing today with start and end dates.
- Batch gain = receipts in the selected period minus faculty-salary allocations to that batch in the period. The prototype README says this is not net profit.
- Receipt numbers are `MOT` + an integer continuing after 1463.
- Batch numbers are derived in the browser from faculty, course, date, and time.

Django enquiry codes (`ENQ-YYYY-####`) are a separate, implemented sequence. They are not concurrency-safe. See `DATABASE_MODEL_REVIEW.md`.
