# Enquiry Management Specification

**Task focus:** OjasIMS-R1-P008 — New Enquiry form enhancement  
**Scope of this document:** Existing enquiry architecture plus the create-modal experience. Listing, search, and follow-up management enhancements remain later tasks (P009 / P010).

## Existing enquiry architecture

| Piece | Location | Notes |
| --- | --- | --- |
| Model | `apps/enquiries/models.py` | `Enquiry`, `EnquiryFollowUp` |
| Form | `apps/enquiries/forms.py` | `EnquiryForm`, `EnquiryFollowUpForm` |
| Views | `apps/enquiries/views.py` | List, create (modal), update, detail, follow-up create |
| URLs | `apps/enquiries/urls.py` | Named routes under `/enquiries/` |
| Create UI | `enquiry_list.html` modal + `includes/enquiry_create_fields.html` | Modal workflow preserved |
| Edit UI | `enquiry_form.html` | Full-page edit; not redesigned in P008 |
| Permissions | `common/permissions.py` | View all current roles; manage excludes Finance; Converted/Closed restricted |
| Courses | `apps/courses.Course` | Active courses only in the create form queryset |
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
- Full follow-up workflow remains on the detail page (P010).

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

## Missing dependencies / pending approvals

| ID | Topic |
| --- | --- |
| B2 | Multi-course, preferred timings, email, qualification, and related prototype fields |
| B16 | Whether the same mobile may have several open enquiries (currently allowed) |
| P009 | Listing / search / filter presentation enhancement |
| P010 | Follow-up management enhancement |

## Acceptance criteria (P008)

- [x] Existing model, form, view, and modal workflow reused
- [x] Form sections and accessible validation presentation improved
- [x] Dynamic active-course select preserved
- [x] No migrations or model changes
- [x] Authorization unchanged
- [x] Automated regression suite green under `config.settings.test`
- [x] Browser checks at key viewports with synthetic data only
