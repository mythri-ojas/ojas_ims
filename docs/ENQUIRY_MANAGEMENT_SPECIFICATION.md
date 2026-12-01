# Enquiry Management Specification

**Task focus:** OjasIMS-R1-P008 (create modal), P009 (listing), and P010 (follow-up workspace)

**Scope of this document:** Enquiry architecture, create modal, listing workspace, and follow-up management.

## Existing enquiry architecture

| Piece | Location | Notes |
| --- | --- | --- |
| Model | `apps/enquiries/models.py` | `Enquiry`, `EnquiryFollowUp` |
| Form | `apps/enquiries/forms.py` | `EnquiryForm`, `EnquiryFollowUpForm` |
| Views | `apps/enquiries/views.py` | List, create (modal), update, detail, follow-up list, follow-up create |
| Helpers | `listing.py`, `followups.py` | Listing filters; follow-up classification and filters |
| URLs | `apps/enquiries/urls.py` | Named routes under `/enquiries/` including `follow-ups/` |
| Create UI | `enquiry_list.html` modal + `includes/enquiry_create_fields.html` | Modal workflow preserved |
| Edit UI | `enquiry_form.html` | Full-page edit; not redesigned in P008 |
| Permissions | `common/permissions.py` | View all current roles; manage excludes Finance; Converted/Closed restricted |
| Courses | `apps/courses.Course` + P011 Course Master | Active courses only in create/edit form querysets; list filters include inactive |
| Tests | `apps/enquiries/tests/` | Models, validators, forms, views, create-form presentation |

Create remains a normal Django POST to `enquiry_create` with CSRF. There is no AJAX persistence and no browser storage of enquiry records.

## New Enquiry form requirements (P008)

- Preserve the modal entry point from the enquiry list.
- Organize existing fields into Student, Course, Enquiry, and Follow-up sections.
- Use design-system labels, required markers, validation styles, and Ocean Teal primary actions.
- Keep server-side validation authoritative; show field-level errors with `is-invalid` and `ojas-field-error`.
- Protect against accidental double submits with a client-side busy state that resets after navigation or modal close.
- Do not add model fields, migrations, or new status/source values.

## Field-mapping table

| Reference (`frontend_v2`) | Django model | Django form | Type | Required | Existing validation | Status | Missing dependency |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `name` | `candidate_name` | `candidate_name` | text | Yes | Strip; min length 2; max 150 | Implemented | — |
| `mobile` | `mobile` | `mobile` | text / tel | Yes | Indian 10-digit `^[6-9]\d{9}$` | Implemented | — |
| Alternate contact | — | — | — | — | — | Not in Django | Model change (B2) |
| `email` | — | — | — | Optional in prototype | — | Not in Django | Model change (B2) |
| `qualification` | — | — | — | Required in prototype | — | Not in Django | Model change (B2) |
| College / institution | — | — | — | — | — | Not in Django | Model change (B2) |
| Location | — | — | — | — | — | Not in Django | Model change (B2) |
| `courseIds` (multi) | `course` FK | `course` | single select | Yes | Must be active course PK | Single course only | Multi-course (B2) |
| `preferredTimings` | — | — | — | Required in prototype | — | Not in Django | Model / choices (B2) |
| Training preferences | — | — | — | — | — | Not in Django | Business decision |
| `source` | `source` | `source` | select | Default Walk-in | Existing `EnquirySource` | Implemented | — |
| Status (default New) | `status` | `status` | select | Default New | Role-filtered choices | Implemented | — |
| Assigned counsellor | `assigned_to` | `assigned_to` | select | Optional | Active users; blank → creator | Implemented | — |
| Next follow-up | `next_follow_up_at` | `next_follow_up_at` | datetime-local | Optional on create | Datetime formats | Implemented | — |
| Planned action | `next_follow_up_action` | `next_follow_up_action` | select | Optional | `FollowUpAction` | Implemented | — |
| Remarks / notes | `remarks` | `remarks` | textarea | Optional | Blank allowed | Implemented | — |

Prototype-only fields were **not** added during P008.

## Required and optional fields (create)

**Required:** `candidate_name`, `mobile`, `course`  
**Optional:** `source` (defaults to Walk-in), `status` (defaults to New), `assigned_to`, `next_follow_up_at`, `next_follow_up_action`, `remarks`

## Validation rules

- Candidate name: trimmed; at least two characters.
- Mobile: existing Indian mobile validator; text input with `inputmode="numeric"` (no spinner).
- Course: required; queryset limited to `Course.objects.filter(is_active=True)`.
- Status: Converted/Closed only for Admin, Manager, Director.
- Email / multi-course / preferred timings: not validated because fields do not exist.
- Server validation remains authoritative. The create form uses `novalidate`.

## Course selection behavior

- Native Bootstrap select of active courses ordered by name.
- Empty active-course master shows an accessible status message in the Course Preferences section.
- Selected course is preserved after validation errors.
- Inactive course IDs are rejected by the form queryset.

## Status and source choices

**Sources:** Walk-in, Phone, WhatsApp, Website, Social Media, Referral  
**Statuses:** New, Contacted, Follow-up, Interested, Not Interested, Joined/Converted, Closed  

Create defaults to New / Walk-in. Counsellor create choices omit Converted/Closed.

## Duplicate-enquiry behavior

- No unique constraint on mobile.
- Multiple enquiries for the same contact number are allowed.
- No merge, warning banner, or uniqueness rule was introduced (pending B16).

## Follow-up creation behavior on New Enquiry

- Optional `next_follow_up_at` and `next_follow_up_action` may be set at create time on the enquiry row.
- Creating an enquiry does **not** automatically insert an `EnquiryFollowUp` history row.
- Full follow-up workspace is `/enquiries/follow-ups/` (P010); recording remains on the detail modal.

## Permissions

| Action | Who |
| --- | --- |
| View list / detail | All current enquiry view roles, including Finance |
| Open New Enquiry / POST create | Manage roles (Finance excluded) |
| Set Converted / Closed | Admin, Manager, Director (and superuser as Admin) |

Unauthorized direct POSTs to `enquiry_create` return 403.

## Submission workflow

1. Authorized user opens `#newEnquiryModal`.
2. POST `/enquiries/new/` with CSRF token.
3. On success: save with `created_by`; if assignee blank, assign current user; flash success; redirect to list.
4. On failure: HTTP 400; re-render list with `show_create_modal=True`; values and errors preserved; modal reopens.

## Listing requirements (P009)

Implementation lives in `apps/enquiries/listing.py`, `views._enquiry_list_context`, and `enquiry_list.html`.

### Summary cards

Four overall cards (not filter-scoped):

| Card | Definition | Click-through |
| --- | --- | --- |
| Total Enquiries | Count of all enquiry rows | Clear list URL |
| New Enquiries | Status `NEW` (same meaning as P007) | `?status=NEW` |
| Interested | Status `INTERESTED` | `?status=INTERESTED` |
| Follow-up | Status `FOLLOW_UP` | `?status=FOLLOW_UP` |

Follow-up **status** count is not the same as P007 “Enquiry Follow-ups” (due today/overdue). The listing page documents this distinction in the UI.

### Displayed columns

Enquiry ID, student name, contact, course (single FK), enquiry date (`created_at`), status, next follow-up, actions.

Not shown (B2): preferred timings, email, qualification, multi-course lists.

### Searchable fields

Case-insensitive partial match on `candidate_name`, `mobile`, and `enquiry_code`. Alternate contact and email are not searchable until B2.

### Supported filters

| Filter | Behavior |
| --- | --- |
| Status | Existing `EnquiryStatus` values; invalid values ignored |
| Course | All courses including inactive (labeled “inactive”) so historical rows remain findable |
| From / To date | Inclusive local-date range on `created_at`; invalid range shows an error and skips date filtering |
| Preferred timing | **Not supported** (B2) |

Independent filters combine with AND. Search fields combine with OR. Apply Filters submits GET. Reset Filters returns to `enquiry_list` with defaults.

### Sorting

Allowlist only: `latest` (default), `oldest`, `name_asc`, `name_desc`. Invalid sort values fall back to `latest`. Secondary key is always `id`.

### Pagination

Default page size 20. Allowlist: 10, 20, 50. Invalid sizes fall back to 20. Invalid/out-of-range pages use Django `Paginator.get_page`. Filter, sort, and page size persist across pages via query string.

### Result count

`Showing X-Y of Z enquiries` uses the filtered queryset count. Summary cards remain overall.

### Empty states

- No enquiries: empty-state panel; New Enquiry only when permitted.
- No matches: empty-state panel with Reset Filters.

### Actions

View (detail), Follow-up (detail, manage roles), Edit (update, manage roles). P008 New Enquiry modal unchanged.

### Query optimization

`select_related("course", "assigned_to", "created_by")` on the base queryset. No M2M joins. No new indexes in this task. Listing query count is kept low enough for the page (verified in tests).

### Authorization

`can_view_enquiries` for listing. Counts, search, and filters use the same authorized queryset (all roles that can view currently see all enquiries). Finance cannot create or edit.

## Missing dependencies / pending approvals

| ID | Topic |
| --- | --- |
| B2 | Multi-course, preferred timings, email, qualification, and related prototype fields |
| B16 | Whether the same mobile may have several open enquiries (currently allowed) |
| — | Closed-enquiry reopening rules; dedicated completion entity; reminder notifications (out of scope) |

## Acceptance criteria (P008)

- [x] Existing model, form, view, and modal workflow reused
- [x] Form sections and accessible validation presentation improved
- [x] Dynamic active-course select preserved
- [x] No migrations or model changes
- [x] Authorization unchanged
- [x] Automated regression suite green under `config.settings.test`
- [x] Browser checks at key viewports with synthetic data only

## Acceptance criteria (P009)

- [x] Four summary cards with documented overall counts
- [x] Search, status, course, and created_at date filters
- [x] Preferred timing filter deferred (B2)
- [x] Allowlisted sort and page size
- [x] Server-side pagination with filter persistence
- [x] Empty states and existing actions preserved
- [x] P008 New Enquiry modal preserved
- [x] No migrations or model changes

## Follow-up architecture (P010)

Outstanding follow-ups are derived from the enquiry row’s `next_follow_up_at`, not from history rows. Each open enquiry contributes at most one outstanding schedule. Recording a follow-up inserts an `EnquiryFollowUp` history row and atomically updates enquiry status / next schedule via the existing POST workflow.

### Entry points

- Enquiry list header link **Follow-ups** → `enquiry_followup_list`
- Enquiry list / dashboard **Follow-up** / **Record** actions → `enquiry_detail?record_followup=1` (opens modal)
- Dashboard KPI **Enquiry Follow-ups** → `enquiry_followup_list?category=due`
- Detail page **Record Follow-up** modal → `enquiry_followup_create` (POST only)

No new top-level sidebar item. Follow-ups stay under Enquiry navigation.

### Classification definitions

| Category | Definition | Notes |
| --- | --- | --- |
| Due now (`due`) | `next_follow_up_at <= now`, exclude Converted/Closed/Not Interested | Same as P007 / C18 KPI |
| Today | Local calendar date of `next_follow_up_at` equals today | Date bucket; may include future times today |
| Overdue | Local calendar date before today | Date bucket; not identical to datetime overdue |
| Upcoming | Local calendar date after today | Nearest first |
| Unscheduled | Non-terminal with null `next_follow_up_at` | Optional filter |
| Completed | History rows in `EnquiryFollowUp` | Shown on detail; not counted as outstanding |

Summary cards: Today, Overdue, Upcoming (overall authorized counts). Table count reflects active filters. Due-now is exposed as a separate control matching the dashboard KPI.

### Scheduling and rescheduling

- Staff set next date/time and planned action on the existing follow-up form.
- Open statuses Contacted / Follow-up / Interested still require a next follow-up timestamp.
- Rescheduling overwrites `Enquiry.next_follow_up_at` while preserving history rows (no separate reschedule entity).
- Past dates are not newly restricted.

### Status management

Existing status choices and Converted/Closed role restrictions are unchanged. P014 adds **Convert to Admission** (convert roles) which creates an `Admission` and sets status `CONVERTED` atomically; setting Converted alone via follow-up/edit without an admission row remains possible for legacy paths and should be avoided in normal workflow.

### Conversation remarks and history

- Remarks are required on each history row; rendered as escaped text.
- History on detail is ordered newest first with action, remarks, status after, next schedule, and recorded-by (`created_by` from the authenticated user).
- Assignee (`assigned_to`) is displayed separately from recorded-by.

### Permissions

View roles can open the follow-up workspace. Finance cannot record follow-ups. Direct POST to `enquiry_followup_create` remains manage-only with CSRF.

### Query optimization

`select_related` on course/assignee/created_by; latest remarks loaded with one ordered history query for the current page. No migrations or indexes in P010.

## Acceptance criteria (P010)

- [x] Follow-up workspace with Today / Overdue / Upcoming cards
- [x] Due-now filter aligned with dashboard KPI
- [x] Search, status, course, assignee, date range, category filters
- [x] Enhanced Record Follow-up modal with student summary sections
- [x] History presentation and recorded-by preserved
- [x] P009 listing and P008 create modal preserved
- [x] No models or migrations changed
- [x] Automated suite green under `config.settings.test`
