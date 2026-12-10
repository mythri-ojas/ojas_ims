# Faculty Master Specification (Phase A — Design Proposal)

**Task:** OjasIMS-R1-P012  
**Status:** Phase B implemented (approved decisions C23)  
**Branch:** `feature_1` (P011A baseline `5945df0`; P012 uncommitted until checkpoint)  
**Surface:** `/faculty/` (`faculty_list`)

Phase A proposals were approved and implemented: new `apps.faculty`, no faculty code, optional faculty type, simple Course M2M, no User login FK, tighter manage roles, sidebar Faculty link, server-side `created_by`/`updated_by`.

---

## 1. Business purpose

Faculty Master is the authoritative catalogue of institute trainers and their course expertise. It prepares P013 Batch Management and later finance work without implementing batches, salaries, or payments in this task.

Intended consumers after approval:

| Consumer | Use |
| --- | --- |
| P013 Batches | Select active faculty; course-based allocation |
| Future reporting | Faculty-wise batch lists |
| P019 Compensation / payments | Agreements and payouts keyed to faculty (and later batch/course) |
| Operations | Activate/deactivate trainers without deleting history |

Out of scope for P012: batch scheduling, faculty login, salary formulas, payout processing, Aadhaar/PAN/bank/document uploads, permanent delete.

---

## 2. Existing architecture (inspection)

| Area | Finding |
| --- | --- |
| Faculty app | **None** — `apps/faculty` does not exist; not in `INSTALLED_APPS` |
| Faculty / employee model | **None** |
| Prototype | Free-text `facultyName` on admission/batch flows; demo `facultySalary`; no faculty master page |
| `accounts.User` | Login users with roles Admin, Manager, Finance, Counsellor, Coordinator, Director, Receptionist. Optional `phone_number`. No Faculty role (B15) |
| `courses.Course` | Working P011 master: `name`, `is_active`, timestamps. Seeded courses. No faculty FK |
| `batches` | Stub app; empty `models.py`; no URLs |
| `audit` | Stub; empty models. Enquiry uses `created_by` only |
| `finance` | Stub; future home for payout rows (ARCHITECTURE_BASELINE / P13) |
| Permissions | `common.permissions` — enquiry + course helpers; `role_required` |
| Mobile validation | `common.validators.validate_indian_mobile` (10-digit Indian) |
| Pagination | `common.pagination.paginate_queryset`; Course Master page sizes 10/20/50 |
| Sidebar | Dashboard, Enquiry, Courses, Admissions |
| Decision **B4** | Still pending: where faculty lives; salary scheme |
| Decision **B5** | Batch number may use faculty initials — blocked for P013 |
| Proposal **P10** | Create `faculty` app only after B4 approved; do not store faculty as free text on batches |

**Conclusion:** There is no existing Faculty model to reuse or duplicate. A dedicated app is required if Faculty Master proceeds. Reusing `User` as the faculty record is rejected for R1 (trainers ≠ login accounts; README excludes faculty login).

---

## 3. Recommended Django application location

| Option | Verdict |
| --- | --- |
| New `apps.faculty` | **Recommended** — matches ARCHITECTURE_BASELINE, DATABASE_MODEL_REVIEW, FEATURE_GAP, P10 |
| Hang fields on `courses.Course` | Rejected — faculty is a person, not a course attribute |
| Store free text on future Batch | Rejected — P10; breaks allocation and reporting |
| Put model inside `batches` before Batch exists | Rejected — wrong boundary; batches still stub |
| Put model inside `accounts` | Rejected — conflates trainers with authenticated users |

**Proposal F1:** Create Django app `apps.faculty`, register in `INSTALLED_APPS`, mount at `/faculty/`.

Requires explicit approval (new app + B4 location answer).

### Proposed folder structure (Phase B, after approval)

```text
apps/faculty/
  __init__.py
  apps.py
  models.py
  admin.py
  forms.py
  listing.py
  views.py
  urls.py
  migrations/0001_initial.py
  templates/faculty/
    faculty_list.html
    faculty_form.html
  tests/
    __init__.py
    test_faculty_master.py
```

Pattern mirrors Course Master (P011): forms + listing helpers + views + templates + focused tests.

---

## 4. Proposed Faculty model

```text
Faculty
  id (PK)
  code?                    — see §7 (needs format approval)
  name
  mobile
  alternate_mobile?
  email?
  qualification?
  experience_years?
  faculty_type?            — see §8 (needs R1 approval)
  joining_date?
  address?
  remarks?
  is_active
  created_at / updated_at
  created_by / updated_by? — see §9
  courses (M2M → Course)   — see §6
```

No salary, percentage, bank, identity-document, or User-required fields in this proposal.

---

## 5. Complete field-mapping table

| Proposed field | Business purpose | Django type | Max / notes | Required | Default | Validation | Unique | Existing equivalent | Approval |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Internal PK | Stable identity for FKs (batches later) | `BigAutoField` | — | Auto | — | — | Yes | None | **Recommend include** |
| Faculty code | Human-readable id; possible P013 input | `CharField` | 20 | If approved: auto | Generated | Format TBD | Yes if present | None | **Needs format approval (§7)** |
| Faculty name | Display and selection | `CharField` | 100 | Yes | — | Trim; min length 2 | No (allow same names) | Prototype free text only | **Recommend include** |
| Mobile | Primary contact | `CharField` | 10 | Yes | — | `validate_indian_mobile` | **No** (do not invent uniqueness; B16 is enquiry-only) | None | **Recommend include** |
| Alternate mobile | Secondary contact | `CharField` | 10 | No | `""` | Blank or same mobile validator | No | None | **Recommend optional** |
| Email | Contact / future notices | `EmailField` | 254 | No | `""` | Email format when non-blank | No | None | **Recommend optional** |
| Qualification | Professional profile | `CharField` | 100 | No | `""` | Trim | No | None | **Recommend optional** |
| Experience | Teaching/industry years | `PositiveSmallIntegerField` null | 0–80 | No | `null` | Non-negative; reject absurd upper bound in form | No | None | **Recommend optional** |
| Faculty type | Employment classification | `CharField` + choices | 20 | No or Yes if required | `""` or Full-time | Choice allowlist | No | None | **Needs R1 decision (§8)** |
| Joining date | Ops / tenure | `DateField` null | — | No | `null` | Not future-dated beyond policy (allow today) | No | None | **Recommend optional** |
| Address | Contact | `TextField` | ~500 char form limit | No | `""` | Length cap in form | No | None | **Recommend optional** |
| Remarks | Internal notes | `TextField` | ~1000 form limit | No | `""` | — | No | None | **Recommend optional** |
| Active status | Available for new batches | `BooleanField` | — | Yes | `True` | Toggle via POST | No | Course `is_active` pattern | **Recommend include** |
| Created / updated | Audit timestamps | `auto_now_add` / `auto_now` | — | Auto | — | — | No | Course / Enquiry | **Recommend include** |
| Created-by / updated-by | Actor stamps | `FK` → `User` null | — | Set in view | `null` | Server-set only; never from POST | No | Enquiry `created_by` | **Recommend include** (§9) |
| Course expertise | Many courses per faculty | `ManyToManyField(Course)` | — | No (allow zero?) | empty | Valid course PKs; preserve inactive links | — | None | **Recommend M2M (§6)** |
| User account link | Optional login mapping | `OneToOneField(User)` null | — | No | `null` | Unique when set | Yes when set | None | **Recommend omit R1 (§10)** |
| Salary / % / bank / ID docs | Compensation / KYC | — | — | — | — | — | — | Prototype demo only | **Exclude** (P019 / out of scope) |

Do not make optional fields mandatory without approval.

---

## 6. Faculty ↔ Course relationship

### Design

| Option | Verdict |
| --- | --- |
| Simple `ManyToManyField` on `Faculty` to `courses.Course` | **Recommended** for expertise mapping |
| Explicit through model with extra columns | **Defer** until a through-row attribute is approved (e.g. proficiency, agreement dates, per-course compensation) |
| Free-text course names on Faculty | Rejected — Course Master exists |
| Modify `Course` model to hold faculty FKs | Rejected — unnecessary Course change; wrong cardinality |

**Proposal F2:** `courses = models.ManyToManyField("courses.Course", related_name="faculties", blank=True)`.

Do **not** change `Course` fields. Only add the reverse M2M from Faculty.

### Activation / history rules

| Event | Behavior |
| --- | --- |
| Course deactivated | Keep M2M rows; list/filter still show course name with “(inactive)” where needed |
| Faculty edit | Course picker offers **active** courses for new selection; **already linked inactive** courses remain selected and are not silently removed |
| Empty Course Master | Allow save with no courses if approved; show accessible empty-state message |
| New batch selection (P013) | Use active faculty ∩ expertise on active course (documented dependency; not built here) |

Query listing: `prefetch_related("courses")`; filter by course with `distinct()` to avoid duplicate faculty rows from M2M joins.

---

## 7. Faculty code

Prototype has no faculty code. Enquiry uses `ENQ-YYYY-####` via `Max()` (not concurrency-safe). Architecture warns against inventing new number formats without approval.

### Options (choose one)

| ID | Option | Format | Generation | Immutable | Notes |
| --- | --- | --- | --- | --- | --- |
| C-A | **Omit code in R1** | Use PK in UI as secondary id | — | — | Simplest; P013 can use faculty **name initials** once B5 decided |
| C-B | Yearly sequence | `FAC-YYYY-####` | On first save; unique constraint | Yes after assign | Mirrors enquiry; needs concurrency-safe helper (not Max-only) |
| C-C | Global sequence | `FAC-####` | On first save | Yes after assign | Shorter; still needs safe generator |

**Recommendation:** Prefer **C-A (omit)** for P012 unless operations require a printable code now. If a code is required, prefer **C-B** with a concurrency-safe generator (not copy of enquiry `Max()`), immutable after create, unique DB constraint. No backfill of historical rows (none exist).

**P013 dependency:** Batch number format (B5) may use faculty initials/name fragments. Faculty Master must expose a stable `id` and `name` regardless of whether `code` exists. Document: do not hardcode prototype’s browser batch-number formula.

---

## 8. Faculty type

Proposed choices: Full-time, Part-time, Visiting.

| Question | Recommendation |
| --- | --- |
| Required for R1? | **Useful but not mandatory** for batch create. Include as **optional** choice field if approved |
| Drive salary? | **No** — type must not imply compensation |
| Extra types? | Do not add without approval |

**Proposal F3:** Optional `faculty_type` with TextChoices `FULL_TIME`, `PART_TIME`, `VISITING`; blank allowed. Or defer the column entirely until ops confirms they will filter on it.

---

## 9. Audit and actor stamps

| Mechanism | Status | Proposal for P012 |
| --- | --- | --- |
| `audit.AuditEvent` | App empty | Do not invent event schema in P012 |
| `created_by` / `updated_by` on Faculty | Enquiry pattern exists | **Include** nullable FKs to `AUTH_USER_MODEL`; set only in views from `request.user` |
| Course Master | No created_by | Faculty has more PII; actor stamps justified |

Use `transaction.atomic` when saving Faculty + M2M in one request.

---

## 10. Faculty ↔ User relationship

| Option | Recommendation |
| --- | --- |
| No User relationship in R1 | **Recommended** |
| Optional nullable `OneToOneField(User)` | Defer until faculty login / portal is approved |
| Treat every faculty as `User` | Rejected — conflicts with “no faculty login” / R1 scope |
| Reuse employee/staff model | None exists |

**Proposal F4:** No User FK on Faculty in P012. Do not create login accounts. Do not modify `accounts.User` or auth.

Created-by / updated-by are **actor** links only, not “this faculty is this user.”

---

## 11. Proposed permissions

Do not blindly copy enquiry manage roles for create/edit: faculty records hold personal contact data and are HR/ops oriented. Finance needs read access for future payouts.

| Action | Proposed roles |
| --- | --- |
| View list / detail | Admin, Manager, Finance, Counsellor, Coordinator, Director, Receptionist (same as course/enquiry **view**) |
| Create, edit, assign courses, activate, deactivate | Admin, Manager, Coordinator, Director |

Excluded from manage: **Finance** (view-only), **Counsellor**, **Receptionist** (CRM front desk — view catalogue if needed, no write).

| Action | Mechanism |
| --- | --- |
| Permanent delete | **Not implemented** |
| Server checks | `@login_required` + `role_required(can_view_faculty \| can_manage_faculty)` |
| CSRF | Required on all POST (create, update, toggle) |

Helpers in `common/permissions.py`: `can_view_faculty`, `can_manage_faculty`, `faculty_permission_flags` (same pattern as courses).

**Proposal F5:** Approve the manage-role set above (differs from Course Master, which allows Counsellor/Receptionist to manage courses).

Alternative if business wants parity with Course Master: reuse `COURSE_MANAGE_ROLES` exactly — call out explicitly if preferred.

---

## 12. Migration strategy (after approval only)

| Item | Plan |
| --- | --- |
| New tables | `faculty_faculty`; M2M table `faculty_faculty_courses` (Django default name) |
| Dependencies | `courses.0001_initial` (and later course migrations already applied); `accounts` for created_by/updated_by if included |
| Constraints | Unique `code` if approved; indexes on `name`, `mobile`, `is_active`, `faculty_type` |
| Data impact | Additive; no existing faculty rows; no Course column changes |
| Forward | `makemigrations` + migrate on **isolated** test/throwaway DB only in Phase B |
| Rollback | Reverse 0001 drops new tables only; no data loss to other apps |
| Production | Do not migrate production in this task; no Neon connection |
| Applied migrations | Never edit existing migration files |

**Proposal F6:** Single additive `faculty.0001_initial` after field set approval. No Course schema change.

---

## 13. Existing module impact

| Module | Impact if Phase B approved |
| --- | --- |
| `config.settings` | Add `apps.faculty` |
| `config/urls.py` | `path("faculty/", include(...))` |
| Shell / sidebar / breadcrumbs | Faculty nav + active state (like Courses) |
| `common/permissions.py` | New helpers |
| Course Master | Unchanged behavior; M2M reverse only |
| Enquiry | No change |
| Batches / Admissions / Finance / Audit | No implementation in P012; docs only |
| User / auth | No change |

---

## 14. Pending business approvals (gate for Phase B)

Answer these before any model/migration/code:

| ID | Decision | Recommendation |
| --- | --- | --- |
| **B4-location** | Create `apps.faculty` + `Faculty` model? | **Yes** |
| **F-fields** | Approve field set in §5 (required vs optional)? | As recommended column |
| **F-code** | C-A omit / C-B `FAC-YYYY-####` / C-C `FAC-####`? | **C-A omit** |
| **F-type** | Include Full-time / Part-time / Visiting? Required or optional? | Optional include |
| **F-user** | No User FK vs optional OneToOne? | **No User FK** |
| **F-m2m** | Simple M2M vs through model? | **Simple M2M** |
| **F-zero-courses** | Allow faculty with zero courses? | **Yes** |
| **F-perms** | Tighter manage roles (§11) vs Course Master parity? | **Tighter manage** |
| **F-nav** | Add sidebar **Faculty** after Courses? | **Yes** |
| **F-actors** | Include created_by / updated_by? | **Yes** |
| **B4-salary** | Compensation scheme | Remains **open**; document future only (§15) |
| **B1, B2, B3, B16** | Unrelated | Stay open |

Until these are approved, Phase B must not start.

---

## 15. Future compensation (documentation only — P019)

Do not store salary on Faculty in P012.

Suggested future structure (not implemented):

```text
FacultyCompensationAgreement (faculty app or finance — decide in P019)
  faculty FK
  course FK null (optional scope)
  batch FK null (optional scope)
  scheme: FIXED_MONTHLY | FIXED_BATCH | REVENUE_PCT | HOURLY | PER_SESSION
  amount / percent Decimal
  effective_from / effective_to
  is_active

FacultyPayment / Expense rows → apps.finance (ARCHITECTURE_BASELINE)
```

One faculty may have different agreements per course/batch. Faculty type does not determine scheme.

---

## 16. Proposed UI and navigation (after approval)

Follow P003–P011 design system (tokens, Plus Jakarta Sans / Inter, Bootstrap 5.3).

| Element | Spec |
| --- | --- |
| Sidebar | **Faculty** link after Courses; named URL `faculty_list`; `nav_current "faculty"` |
| Title | Faculty Master |
| Description | Manage institute trainers and course expertise. |
| Summary cards | Total / Active / Inactive — real aggregates |
| List columns | Identifier (code or `#id`), name, mobile, courses (chips/truncated), type (if approved), qualification or experience, status, actions |
| Search | Name, mobile; code/email if those fields approved |
| Filters | Status; course (all courses for history); type if approved; page size 10/20/50 |
| Add | Modal or page form sections: Personal / Professional / Course expertise / Additional — Course Master modal style where appropriate |
| Edit | Dedicated edit page like Course edit |
| Activate/deactivate | POST + CSRF + confirm on deactivate; no delete |
| Empty courses | Accessible message; do not hardcode course names |

Responsive viewports: 320–1920 per DESIGN_SYSTEM. Screenshots later under `docs/verification/p012/`.

---

## 17. Proposed implementation plan (Phase B — only after approval)

1. Create `apps.faculty` and register settings/URLs.  
2. Implement approved `Faculty` model + M2M; additive migration; admin registration.  
3. Permissions helpers; server-side role checks on all views.  
4. Forms, listing helpers (`distinct`, prefetch), views (list/create/update/toggle).  
5. Templates + sidebar/breadcrumbs; design-system components.  
6. Tests under `config.settings.test` (access, CRUD, validation, M2M, inactive course preservation, filters, pagination, CSRF, query budget).  
7. Isolated migration check + full regression suite.  
8. Throwaway DB browser pass + `docs/verification/p012/`.  
9. Update DEVELOPMENT_STATUS, FEATURE_GAP, DATABASE_MODEL_REVIEW, DESIGN_SYSTEM, DECISION_LOG, this spec.  
10. Stop; wait for checkpoint approval before P013.

---

## 18. Acceptance criteria (Phase B)

- [x] Faculty Master staff UI on approved model only  
- [x] List, search, filters, pagination, summary cards  
- [x] Create / edit with validation  
- [x] Course expertise M2M; inactive links preserved on edit  
- [x] Activate / deactivate without delete  
- [x] Permissions enforced server-side  
- [x] No User model / auth changes; no auto logins  
- [x] No salary / payment fields  
- [x] No Course field changes  
- [x] Tests green under `config.settings.test` (127 passed)  
- [x] Docs updated; B1/B2/B3/B16 untouched  

---

## 19. Phase A baseline verification (executed)

| Check | Result |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `5945df0` feat(courses): implement course master management and enquiry integration |
| Working tree | Clean; in sync with `origin/feature_1` |
| `manage.py check --settings=config.settings.test` | 0 issues |
| `makemigrations --check --dry-run` | No changes detected |
| Full pytest | **116 passed** (0 failed, 0 skipped) |

No Phase B code, models, or migrations were created in this task.
