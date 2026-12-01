# Course Master Specification

**Task:** OjasIMS-R1-P011  
**Surface:** `/courses/` (`course_list`)  
**Scope:** Staff Course Master using the existing `courses.Course` model only.

## Business purpose

Course Master is the authoritative catalogue of institute courses for enquiry selection and future batch/admission modules.

## Existing architecture

| Piece | Location |
| --- | --- |
| Model | `apps/courses/models.py` — `Course` |
| Form | `apps/courses/forms.py` — `CourseForm`, `CourseListFilterForm` |
| Listing helpers | `apps/courses/listing.py` |
| Views / URLs | `apps/courses/views.py`, `apps/courses/urls.py` |
| Templates | `course_list.html`, `course_form.html` |
| Permissions | `common.permissions` — `can_view_courses`, `can_manage_courses` |
| Admin | Existing `CourseAdmin` retained |

## Model field mapping

| Proposed field | Existing field | Type | Required | Validation / constraints | Status |
| --- | --- | --- | --- | --- | --- |
| Course name | `name` | CharField(100) | Yes | Unique; trimmed; min length 2; case-insensitive duplicate check in form | Implemented |
| Active / inactive | `is_active` | Boolean | Default True | Toggle via POST | Implemented |
| Created / updated | `created_at`, `updated_at` | DateTime | Auto | — | Implemented |
| Course code | `course_code` | CharField(2), unique | Yes | Two letters A–Z; uppercased on save; required for B5 batch numbers (C24) | Implemented (P013) |
| Category | — | — | — | — | Deferred (approval + migration) |
| Duration | — | — | — | — | Deferred (approval + migration) |
| Standard fee | `standard_fee` | Decimal(10,2), null | No | ≥ 0 when set; Admin/Director only (C26) | Implemented (P015-B1) |
| Description | — | — | — | — | Deferred |
| Created-by / updated-by | — | — | — | — | Deferred; audit app empty |

## Workflows

### Create

Authorized manage roles open Add Course modal → POST `course_create` → redirect to list. Defaults to active when checkbox set.

### Edit

GET/POST `course_update`. Renaming updates the shared course row; related enquiries keep the same FK and show the new name.

### Activate / deactivate

POST `course_toggle_active` with CSRF. Deactivation confirms in the UI. Inactive courses are omitted from New Enquiry / Edit Enquiry active course querysets. Listing and follow-up course filters still include inactive courses for historical findability.

### Deletion

Not implemented. Courses may be referenced by enquiries; permanent delete is out of scope.

## Search and filters

GET filters: name search (`icontains`), status active/inactive, page size 10/20/50 (default 20). Reset returns to `course_list`.

## Summary cards

Overall authorized counts: Total, Active, Inactive. Table count reflects filters.

## Authorization (C22)

| Action | Roles |
| --- | --- |
| View list | Same as enquiry view (includes Finance) |
| Create / edit / activate / deactivate | Same as enquiry manage (Finance excluded) |

No new Django auth permissions or roles.

## Enquiry integration

- P008 create form: active courses only.
- Edit enquiry form: active courses only.
- P009 / P010 course filters: all courses including inactive labels.
- Historical enquiries retain FK after rename or deactivate.

## Future dependencies

- **P013 batches** may need course abbreviations/codes (not invented here).
- Admissions / finance will need approved standard fee (**B3**) before fee columns appear.

## Pending business decisions

| ID | Topic |
| --- | --- |
| B1 | Centre spelling |
| B2 | Enquiry multi-course / timings / email fields |
| B3 | Course fee (and related duration/code/category schema) |
| B16 | Duplicate enquiry mobile policy |

## Acceptance criteria

- [x] Course Master staff UI on existing model
- [x] List, search, status filter, pagination, summary cards
- [x] Create and edit with unique name validation
- [x] Activate / deactivate without deleting history
- [x] Sidebar Courses link (approved for P011)
- [x] No model/migration changes
- [x] Enquiry selection behavior preserved
- [x] Automated tests under `config.settings.test`
