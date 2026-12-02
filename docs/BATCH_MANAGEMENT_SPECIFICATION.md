# Batch Management Specification (Phase A — Design Proposal)

**Task:** OjasIMS-R1-P013  
**Status:** Phase B implemented (C24); P013A acceptance checkpoint
**Branch:** `feature_1` (P012A `ef66115`; P013A checkpoint authorized after verification)
**Surface:** `/batches/` (`batch_list`)

Phase A recommendations were approved and implemented, including narrow `Course.course_code`, B5 numbering, collision suffixes, and dashboard Ongoing Batches.

---

## 1. Business purpose

Batch Management is the authoritative record of scheduled training groups: which course, which faculty, when it runs, and lifecycle status. It prepares:

| Consumer | Use |
| --- | --- |
| P007 Dashboard | Live **Ongoing Batches** KPI |
| P014 Admissions | Select eligible batch; capacity dependency |
| Future receipts / reports | Stable `batch_number` on related records |
| P019 Faculty compensation | Batch-scoped agreements (not in P013) |

Out of scope for P013: admissions, student enrolment counts, fee collection, faculty salary, classroom master, permanent delete.

---

## 2. Existing architecture (inspection)

| Area | Finding |
| --- | --- |
| `apps.batches` | **Installed stub** — empty `models.py`, no URLs, empty `tests.py` / views |
| Batch model | **None** — no duplicate to avoid; first model goes in existing app |
| `courses.Course` | P011 master: `name`, `is_active`, timestamps. **No course code** (B3) |
| `faculty.Faculty` | P012: person + M2M `courses`; `is_active`; no login FK; no faculty code |
| Admissions | Login-only placeholder; no model |
| Dashboard | `ongoing_batches` KPI unavailable (`dashboard.py`); tests assert no `/batches/` URL yet |
| Audit | Stub app; use `created_by` / `updated_by` pattern like Faculty |
| Prototype | Free-text `facultyName`; browser `batchNumber()` from name letters + date + time; status derived from dates (`Upcoming`/`Ongoing`/`Closed`); demo salary/fee |
| Sidebar | Dashboard, Enquiry, Courses, Faculty, Admissions — **no Batches** link |
| Decisions | **B5** batch number format open; **B3** fees/code open; **B17** capacity open; **B4** compensation open |

**Conclusion:** Implement `Batch` inside existing `apps.batches`. Do not create a second batches app. Do not store faculty as free text (P10 / C23).

### Prototype number generator (reference only — do not copy blindly)

```text
firstLetter(facultyName)
+ first 2 A–Z letters of courseName (stripped of non-letters)
+ DDMMYY from start date
+ HH(12h, 2-digit) + MM(2-digit) + AM|PM
```

Example prototype result for Ramesh / Python / 2026-12-07 / 10:00 → `RPY0712261000AM` (minutes always included).  
Task example `RPY07122610AM` omits `:00` minutes — see §9–§10 for the **proposed** Django rules (not the prototype verbatim).

---

## 3. Recommended application location

| Option | Verdict |
| --- | --- |
| `apps.batches.Batch` | **Recommended** — app already installed |
| New app | Rejected — unnecessary |
| Hang batch on Course / Faculty | Rejected — wrong cardinality |

### Proposed folder layout (Phase B, after approval)

```text
apps/batches/
  models.py          # Batch
  forms.py
  listing.py
  services.py        # optional: number generation in atomic block
  views.py
  urls.py
  admin.py
  templates/batches/
    batch_list.html
    batch_form.html
  tests/test_batch_management.py
  migrations/0001_initial.py
```

---

## 4. Proposed Batch model (summary)

```text
Batch
  id (PK)
  batch_number          # unique, immutable after create
  course → Course       # FK PROTECT
  faculty → Faculty     # FK PROTECT
  start_date / end_date
  start_time / end_time?
  max_capacity?         # B17
  training_mode?        # if approved
  status                # SCHEDULED | ONGOING | COMPLETED | CANCELLED
  remarks?
  created_at / updated_at
  created_by / updated_by
```

No standard fee, faculty salary, enrolled count, or classroom FK in P013.

---

## 5. Complete field-mapping table

| Proposed field | Purpose | Existing | Django type | Required | Default | Validation / constraints | Approval |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PK | Stable FK for admissions | None | `BigAutoField` | Auto | — | — | **Include** |
| Batch number | Human id; receipts/reports | Prototype string | `CharField(40)` unique | Auto on create | Generated | Immutable; DB unique | **Include** (B5) |
| Course | What is taught | `Course` | `FK` `PROTECT` | Yes | — | Active for create; preserve inactive on edit | **Include** |
| Faculty | Who teaches | `Faculty` | `FK` `PROTECT` | Yes | — | Active + M2M eligible for course | **Include** |
| Start date | Schedule start | Prototype date | `DateField` | Yes | — | Valid date | **Include** |
| End date | Planned end | Prototype date | `DateField` | Yes | — | ≥ start_date; not auto from course duration | **Include** |
| Start time | Daily start | Prototype time | `TimeField` | Yes | — | Required for numbering | **Include** |
| End time | Daily end | None | `TimeField` null | No* | `null` | If set, after start same day (overnight deferred) | **Needs approval** |
| Max capacity | Seat plan | B17 | `PositiveIntegerField` null | No | `null` | ≥ 1 when set; no enrolment enforce | **Needs B17** |
| Training mode | Delivery channel | None | `CharField` choices | No | `""` | OFFLINE / ONLINE / HYBRID | **Needs approval** |
| Status | Lifecycle | Prototype date-derived | `CharField` choices | Yes | `SCHEDULED` | Transition matrix §14 | **Include** |
| Remarks | Notes | None | `TextField` | No | `""` | Length cap in form | **Include optional** |
| Created/updated | Audit stamps | Pattern | auto now | Auto | — | — | **Include** |
| Created/updated by | Actor | Faculty pattern | `FK` User `SET_NULL` | Server-set | `null` | Never from POST | **Include** |
| Standard fee / salary | Money | Prototype | — | — | — | — | **Exclude** (B3 / P019) |
| Enrolled count | Display | None | — | — | — | Fabrication banned | **Exclude** until P014 |
| Classroom | Conflict | None | — | — | — | — | **Exclude** |

\* Recommendation: **include end_time as required** if conflict warnings or clearer schedules are wanted; otherwise optional.

---

## 6. Course relationship

**Proposal:** `course = ForeignKey("courses.Course", on_delete=PROTECT, related_name="batches")`.

| Rule | Behavior |
| --- | --- |
| New batch | Active courses only |
| Edit | Keep current course even if later inactive; do not silently clear |
| Delete course | Blocked while batches exist (`PROTECT`) |
| Course Master fields | **No change** unless B3 course abbreviation approved separately |

---

## 7. Faculty relationship

**Proposal:** `faculty = ForeignKey("faculty.Faculty", on_delete=PROTECT, related_name="batches")`.

| Rule | Behavior |
| --- | --- |
| New batch | Active faculty whose M2M includes selected course |
| Server validation | Reject faculty not mapped to course (ignore client-only filters) |
| Edit | Preserve historical faculty even if later inactive / unmapped; changing faculty requires re-check eligibility for current course |
| No faculty code | Use PK + name |
| No login / salary | Unchanged |

### Dynamic faculty selection

- Form / page: course change loads eligible faculty (HTMX or small authorized GET JSON).
- If GET endpoint approved: `GET /batches/eligible-faculty/?course=<id>` — login + `can_view_batches` or manage; returns `{id, name}` only (no mobile/email).
- Final POST always re-validates course + faculty + eligibility inside the form/`clean()`.

---

## 8. B3 — Course abbreviation dependency

Batch numbers need a **stable two-letter course token**. Deriving from mutable `Course.name` is **rejected** (renames break uniqueness semantics and historical understanding).

| Option | Verdict |
| --- | --- |
| 1. New `Course.course_code` (2 chars, unique, normalized uppercase) | **Recommended** — maintainable; requires **narrow B3 approval** (code only, not fee/duration) |
| 2. Existing abbreviation field | None exists |
| 3. External mapping table | Overkill for R1 |

### Narrow B3 change proposal (if approved with P013)

| Item | Proposal |
| --- | --- |
| Field | `course_code = CharField(max_length=2)` |
| Unique | Yes |
| Normalization | Uppercase A–Z only |
| Required | Yes after backfill |
| Backfill | One-time data migration with **approved** codes for seeded courses (must be supplied by business — do not invent from names in production data without list) |
| Migration | Additive `courses.0003_…` then batches depends on it |
| Other B3 fields | Fee, duration, category remain **out of scope** |

**Gate:** Without approved `course_code` (or another approved stable token), B5 cannot be implemented safely. Phase B must not invent abbreviations from names.

---

## 9. B5 — Batch numbering proposal

### Composition (recommended)

```text
{FacultyFirstLetter}{CourseCode2}{DDMMYY}{TimeToken}
```

| Part | Rule | Example |
| --- | --- | --- |
| Faculty letter | First Unicode letter of trimmed `faculty.name`, uppercased; if none, use `X` | Ramesh → `R` |
| Course code | Approved `Course.course_code` (2 letters) | Python → `PY` (approved value) |
| Date | `start_date` as `DDMMYY` | 07 Dec 2026 → `071226` |
| Time token | From `start_time` per §10 | 10:00 AM → `10AM` |

**Worked example:** Ramesh + `PY` + 07/12/26 + 10:00 AM → `RPY07122610AM`.

### Generation rules

- Generated **only on the server** at create time.
- Preview in UI is informational; POST ignores client-supplied number.
- **Immutable** after save (see §11).
- Unique DB constraint on `batch_number`.

---

## 10. Time token formatting (for numbers only)

Store schedule as `TimeField`. Format **only** the identifier token:

| Clock time | Token |
| --- | --- |
| 10:00 AM | `10AM` |
| 10:30 AM | `1030AM` |
| 01:00 PM | `01PM` |
| 06:15 PM | `0615PM` |
| 12:00 PM | `12PM` |
| 12:00 AM | `12AM` |

Rules:

- 12-hour clock; `AM`/`PM` suffix.
- Hour always **two digits** (`01`–`12`).
- Minutes omitted when `00`; otherwise two digits.
- Do not store the token string as the only time source.

---

## 11. Collision handling

Collisions arise when same faculty initial + course code + date + time token (common with shared initials).

**Proposed unique strategy (needs approval):**

| Attempt | Identifier |
| --- | --- |
| First | `RPY07122610AM` |
| Second | `RPY07122610AM-02` |
| Third | `RPY07122610AM-03` |

Implementation sketch (Phase B):

1. Inside `transaction.atomic()` with appropriate locking (`select_for_update` on a number-series row **or** retry on `IntegrityError`).
2. Prefer: compute base → insert → on unique violation append `-NN` with `NN` from 02 upward, retry bounded times.
3. Do **not** use unprotected `count()+1`.
4. SQLite tests cover uniqueness/retry shape; document that concurrent proof under PostgreSQL is required before production reliance.

---

## 12. Identifier immutability

**Proposal:** After create, `batch_number` never regenerates when faculty, course, dates, or times change.

| Impact | Note |
| --- | --- |
| Admissions / receipts / reports | Keep a stable printable id |
| Edit form | Show number read-only |
| Regeneration | Separate business approval if ever required |

---

## 13. Dates, times, scheduling conflicts

### Dates

- Both start and end required.
- `end_date >= start_date`.
- Historical starts allowed (no “must be future” rule unless approved).
- Do not auto-calculate end from course duration (no duration field).

### Times

| Option | Recommendation |
| --- | --- |
| Start time only | Minimum for B5 |
| Start + end time | **Recommend both required** for clearer ops and future conflict checks |
| Recurring weekdays | **Defer** — no timetable model in P013 |
| Overnight (end &lt; start) | **Defer** — disallow in R1 or treat as invalid until approved |

### Conflicts (faculty / classroom / capacity)

Reliable blocking needs end time + teaching days + classroom.  

**Proposal for P013:**  
- **Do not** claim faculty conflict prevention.  
- Optional soft advisory later; default **no blocking conflict rules** until scheduling fields + business rule approved.  
- No Classroom Master in P013.

---

## 14. Capacity (B17)

| Option | Recommendation |
| --- | --- |
| Omit capacity | Simpler; P014 harder |
| Optional `max_capacity` | **Recommend include** as planning field only |

- Positive integer when provided.
- List may show capacity.
- P014 hard-blocks new ACTIVE admissions when `max_capacity` is set and filled (ACTIVE count only).
- Batch list UI still has no dedicated enrolled-count column; admission forms show `enrolled/capacity`.
- Scheduling conflict blocking remains deferred under B17.

---

## 15. Batch lifecycle

### Statuses (recommended)

| Code | Label |
| --- | --- |
| `SCHEDULED` | Scheduled |
| `ONGOING` | Ongoing |
| `COMPLETED` | Completed |
| `CANCELLED` | Cancelled |

Do **not** auto-flip status from calendar dates (unlike prototype). Staff actions drive status.

### Proposed transition matrix (needs approval)

| From → To | Allowed? | Who (proposed) |
| --- | --- | --- |
| SCHEDULED → ONGOING | Yes | Manage roles |
| SCHEDULED → CANCELLED | Yes | Manage roles (confirm) |
| ONGOING → COMPLETED | Yes | Manage roles (confirm) |
| ONGOING → CANCELLED | Yes | Admin / Manager / Director only? |
| COMPLETED → * | No reopen | — |
| CANCELLED → * | No reopen | — |
| SCHEDULED → COMPLETED | No (skip ongoing) | — |

No background jobs. No cascade cancel of admissions/payments (none exist yet).

**Ongoing definition for dashboard:** `status == ONGOING` (explicit), not “today between start and end”.

---

## 16. Proposed permissions

Do not copy enquiry manage (includes Counsellor/Receptionist). Align with Faculty Master tightness.

| Action | Proposed roles |
| --- | --- |
| View list / detail / eligible-faculty GET | Enquiry view set (includes Finance) |
| Create / edit | Admin, Manager, Coordinator, Director |
| Status: start / complete | Same manage set |
| Cancel | Admin, Manager, Director (stricter) — **confirm** |
| Permanent delete | **Not implemented** |

Helpers: `can_view_batches`, `can_manage_batches`, optional `can_cancel_batches` in `common.permissions`.

---

## 17. Migration strategy (after approval)

| Item | Plan |
| --- | --- |
| Course | Optional additive `course_code` migration if B3-narrow approved **before** batches |
| Batches | `batches.0001_initial` — `Batch` + indexes + unique `batch_number` |
| FKs | Course, Faculty, User (actors); `PROTECT` on course/faculty |
| Indexes | `status`, `start_date`, `(course, status)`, `batch_number` |
| Data | No existing batches; no backfill of numbers |
| Rollback | Reverse drops batch tables only |
| Prod | No production migrate in this task |

Dependencies: `faculty.0001_initial`, `courses` (with code migration if approved), `accounts`.

---

## 18. Navigation and UI

| Element | Proposal |
| --- | --- |
| Sidebar | **Batches** link after Faculty (before Admissions) — needs approval |
| Title | Batch Management |
| Description | Manage institute training batches and faculty allocation. |
| Primary action | Start New Batch → create page (complex form; page preferred over modal) |
| Cards | Total / Scheduled / Ongoing / Completed — real aggregates |
| List | Number, course, faculty, dates, timing, capacity?, status, actions |
| Search | Number, course name, faculty name |
| Filters | Course, faculty, status, start date range; page size 10/20/50 |
| Admissions later | Reuse `batch_create` view/URL from Admissions CTA without duplicating logic |

Design system: P003–P012 tokens, Bootstrap 5.3, shell unchanged.

---

## 19. Dashboard integration

| Item | Plan |
| --- | --- |
| KPI Ongoing Batches | `available=True`, count `Batch.objects.filter(status=ONGOING)` |
| URL | `/batches/?status=ongoing` (or `ONGOING`) |
| Scope | Same login-visible data as today (dashboard still login-only) |
| Tests | Update `test_dashboard.py` expectations; remove “not implemented” copy |
| Other KPIs | Unchanged |

---

## 20. Future admission integration (P014 docs only)

| Topic | Guidance |
| --- | --- |
| Relationship | `Admission.batch` FK → `Batch` (`PROTECT`) |
| Eligible batches | Prefer `SCHEDULED`/`ONGOING` + matching course |
| Course consistency | Admission course must match batch.course |
| Faculty | Taken from batch (not free text) |
| Capacity | Compare enrolment to `max_capacity` when both exist |
| Completed / cancelled | Not selectable for new admissions |
| Historical | Keep FKs; never cascade-delete batches |

---

## 21. Implementation plan (Phase B — after approval)

1. Resolve gates in §22 (especially B5 + course_code).  
2. Course code migration if approved; backfill with approved codes.  
3. `Batch` model + migration + admin.  
4. Permissions + URLs + listing/forms/views + eligible-faculty endpoint.  
5. Server-side number generator with collision retries.  
6. Status transition actions (POST + CSRF).  
7. Dashboard KPI wiring.  
8. Tests + full regression; isolated migrate.  
9. Browser pass + `docs/verification/p013/`.  
10. Update status/gap/model/design/decision/dashboard docs.  
11. Stop before P014.

---

## 22. Pending business approvals (Phase B gate)

| ID | Decision | Recommendation |
| --- | --- | --- |
| **B5** | Approve number formula §9–§11? | **Yes** as specified |
| **B3-narrow** | Add `Course.course_code` (2-letter, unique) + approved seed codes? | **Yes** — required for safe B5 |
| **B3-codes-list** | Exact codes for existing courses | **Must supply** |
| **End time** | Required / optional / omit? | **Required** |
| **Training mode** | Include OFFLINE/ONLINE/HYBRID? | Optional omit for R1 unless needed |
| **Capacity** | Optional `max_capacity`? | **Yes optional** (B17 enforcement later) |
| **Conflicts** | Block overlaps in P013? | **No** |
| **Status matrix** | Approve §15 transitions? | As proposed |
| **Cancel roles** | Stricter than edit? | Admin/Manager/Director |
| **Manage roles** | Same as Faculty manage? | **Yes** |
| **Nav Batches** | Sidebar link? | **Yes** |
| **Immutability** | Never regenerate number? | **Yes** |
| **B1, B2, B4, B16** | Unrelated | Stay open |
| **B17** | Enforcement | Stay open (field optional only) |

---

## 23. Acceptance criteria (Phase B)

- [x] Batch model in `apps.batches` with approved fields only  
- [x] Server-side unique immutable batch numbers (B5)  
- [x] Course/faculty FKs + eligibility validation  
- [x] List/search/filters/pagination/summary cards  
- [x] Create/edit; status transitions per matrix  
- [x] Dashboard Ongoing Batches live + linked  
- [x] No admissions, fees, salary, enrolled fakes  
- [x] Tests + isolated migrations green (138 passed)  
- [x] Docs updated; B1/B2/B4/B16 open; B3 fee remainder open; B17 enforcement open  

---

## 24. Phase A baseline verification

| Check | Result |
| --- | --- |
| P012A checkpoint | `ef66115` feat(faculty): implement faculty master and course expertise management |
| Working tree after commit | Clean (at Phase A start post-commit) |
| Tests at P012A | **127 passed** |
| Batches app | Stub only — no Batch model yet |
| Production | Not contacted |

No Phase B code or migrations were created in this Phase A document task beyond this specification file.

---

## P015-B2F note (finance dependency)

Payments store `Payment.batch_at_payment` (FK to `Batch`, `PROTECT`) as the collection-time snapshot (C28). Deleting a batch that has attributed payments is blocked. Dashboard batch-wise collections use this snapshot, not the admission's current batch after a transfer. Faculty compensation (P019) still needs separate entitlement rules beyond batch attribution alone.
