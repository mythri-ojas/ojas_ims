# Architecture Baseline

Observed on branch `feature_1` at commit `91c551c`. Reviewed again in OjasIMS-R1-P002 on 25 November 2026. This document records the structure as it is. Proposed improvements are not implemented.

## Suitability for Release 1

The modular monolith is a sound base for continued Release 1 work. Authentication, the custom user model, courses, and enquiry follow-up are real implementations. Migrations match the models (`makemigrations --check` reported no drift). The isolated test suite passed (see `BASELINE_TEST_REPORT.md`).

No folder rewrite is required before the next task. Layout and branding can proceed on the current templates. Admissions, batches, fees, and faculty should wait for the boundary and business decisions below. There is no `services` or `selectors` package. Enquiry list filters and the follow-up update live as functions in `apps/enquiries/views.py`. `EnquiryQuerySet` is the only reusable query object.

## What exists

OjasIMS is a single Django project. Domain code lives under `apps/`. Shared helpers live in `common/`. Project configuration lives in `config/`. Shared chrome lives in `templates/` and `static/`.

```text
ojas_ims/
├── apps/
│   ├── accounts/       # custom User, admin
│   ├── core/           # dashboard view
│   ├── courses/        # Course model, admin, seed migration
│   ├── enquiries/      # models, forms, views, templates, tests
│   ├── batches/        # empty stub
│   ├── admissions/     # placeholder list view only
│   ├── finance/        # empty stub
│   ├── certificates/   # empty stub
│   ├── reports/        # empty stub
│   └── audit/          # empty stub
├── common/             # choices, validators, pagination, enquiry permissions
├── config/
│   ├── settings/       # base, local, production, test
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── templates/          # layouts, includes, registration/login
├── static/css/base.css
├── static/images/branding/mythri-ojas-logo.jpg
├── docs/reference/frontend_v2/                   # prototype, untracked at inspection
├── requirements/
├── render.yaml
└── build.sh
```

There is no `services` package, no `selectors` module, and no `common/__init__.py`. `common` still imports because the project root is on the Python path.

## Application responsibilities

| App | Responsibility today | Persistence |
| --- | --- | --- |
| accounts | `User` extends `AbstractUser` with `role` and `phone_number`. Django admin registration. Login uses `django.contrib.auth.urls`. | Migration `0001_initial` |
| core | Authenticated dashboard. Enquiry totals and overdue follow-ups are real. Admission count and today’s collection are hardcoded `0`. | No models |
| courses | `Course` with unique `name` and `is_active`. Admin. Data migration seeds eight course names. No fee field and no public views. | `0001_initial`, `0002_seed_default_courses` |
| enquiries | Enquiry and follow-up models, filters, create, update, detail, role checks, admin, templates, tests. | `0001_initial` |
| batches | App package only. | None |
| admissions | Login-required placeholder page. Empty model module. | None |
| finance | App package only. | None |
| certificates | App package only. Not approved to build. | None |
| reports | App package only. | None |
| audit | App package only. No audit writes from enquiry saves. | None |

`INSTALLED_APPS` matches this list. `config/urls.py` mounts admin, Django auth URLs, `core`, `enquiries`, and `admissions` only.

## Request flow that is working

1. `SecurityMiddleware`, WhiteNoise, sessions, CSRF, auth, messages, clickjacking.
2. Login at `/accounts/login/` (`LOGIN_URL = "login"`). Success redirects to `dashboard`.
3. Enquiry views use `@login_required` and `common.permissions.role_required`.
4. Follow-up create saves `EnquiryFollowUp` and updates the parent enquiry inside `transaction.atomic`.
5. Enquiry codes are assigned in `Enquiry.save` as `ENQ-{year}-{sequence}` by reading `Max(enquiry_code)`.

## Patterns to keep

- Modular apps and the custom user model.
- ModelForms for enquiry input, including role-limited status choices.
- `EnquiryQuerySet.overdue_follow_ups()` as the reusable query for dashboard and list stats.
- Named URLs and the shared `templates/layouts/base.html` shell.
- Existing migrations. Do not squash, delete, or reset them.

## Proposed improvements (not approved to implement)

These are recommendations only.

1. **Service functions** inside the app that owns the transaction, for example `apps/enquiries/services.py`. Views stay thin. Do not introduce a global services framework.
2. **Query helpers** next to models when a filter is reused, following `EnquiryQuerySet`. A separate `selectors.py` is justified only when a query is shared by several views.
3. **Presentation assets**, when UI work starts: `static/css/tokens.css` for the approved custom properties, `static/fonts/` for licensed WOFF2 files, and small includes under `templates/includes/` for KPI cards, page headers, and empty states. Do not create a new Django app for UI.
4. **Branding constant** in settings or `apps/core` (logo static path, product name, institute display name). One place, no new app.
5. **Faculty.** There is no faculty app. Prefer a `Faculty` model in a new app only after approval. Until then, do not hang faculty fields off `Course` or store faculty as free text copied from the prototype.
6. **Permission helpers** per module beside `common/permissions.py`, still using the same `role_required` decorator. Dashboard and admissions should call helpers when their real screens are built.
7. **Identifier generation** should move to a locked or retrying helper before any new business numbers are added. Do not rewrite enquiry codes until a migration and backfill plan is approved.
8. **`common/__init__.py`** so the shared package is explicit. Harmless, but not required for current imports.
9. **README drift.** `README.md` still says enquiry models are next and that `build.sh` does not migrate. The code has the enquiry module, and `build.sh` runs `migrate`. Update the README in a documentation task; do not treat the README as the code’s status.

Do not move templates, split apps, or rename Python packages in a feature task.

## URL map

| Name | Path | View |
| --- | --- | --- |
| admin | `/admin/` | Django admin |
| login, logout, password views | `/accounts/…` | `django.contrib.auth` |
| dashboard | `/` | `core.views.dashboard` |
| enquiry_list | `/enquiries/` | list and filters |
| enquiry_create | `/enquiries/new/` | create |
| enquiry_detail | `/enquiries/<pk>/` | detail |
| enquiry_update | `/enquiries/<pk>/edit/` | update |
| enquiry_followup_create | `/enquiries/<pk>/follow-ups/new/` | POST follow-up |
| admission_list | `/admissions/` | placeholder |

## Frontend reference map

Prototype entry: `docs/reference/frontend_v2/index.html`. Screens are injected from `pages/*.html` and `js/config.js`. Navigation in the prototype: Dashboard, Enquiry, Admissions, Revenue Dashboard. Django sidebar today: Dashboard, Enquiry, Admissions. Revenue is not routed. The functional comparison is in `FEATURE_GAP_ANALYSIS.md`. The table of existing relationships is in `DATABASE_MODEL_REVIEW.md`.

## Application boundary recommendations (P002, not implemented)

| Concern | Recommendation | Class |
| --- | --- | --- |
| Faculty master | A later `faculty` app is justified. Faculty in the prototype is a named person with a salary allocation, not a login and not a field on `Course`. Keep faculty out of `accounts.User` unless the business later requires every teacher to sign in. | Pending approval. Do not create the app in a feature task. |
| Students | Keep student identity inside `admissions`. The prototype stores name, mobile, email, and qualification on the admission. A separate students app is not justified until one person must hold several admissions under one profile. | Not required now. |
| Institute settings and branding | Keep branding files in `static/images/branding/` and tokens in CSS. A future institute profile (legal name, address, receipt lines) belongs in `core`, not a new app. | Recommended when receipt text is approved. |
| Expenses | `finance` should own expenses, payments, and receipts. | Recommended. App already exists and is empty. |
| Faculty salary | Compensation terms belong with faculty. Money paid out, including a split across batches, belongs in `finance` as expense or payout rows. `reports` should read those rows and not own them. | Recommended. Percentages are not approved. |
| Certificates | Leave the empty app unused until a certificate specification is approved. | Not required for the next task. |
| Audit | Keep `audit` as the home for a future event model. Do not scatter audit tables across apps. | Recommended when the first audited action is specified. |

## Deployment observations (not exercised)

`render.yaml` defines a free web service `ojas-ims`, Python 3.13.9, `DJANGO_SETTINGS_MODULE=config.settings.production`, `autoDeploy: true`, health check `/accounts/login/`. Build is `bash build.sh`. Start is `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`. `build.sh` installs `requirements.txt`, runs `migrate --noinput`, then `collectstatic`. WhiteNoise uses `CompressedStaticFilesStorage`. `DATABASE_URL` is dashboard-only. Media uses local disk, which does not survive a free-tier restart. This review did not call Render or Neon. Details and the migrate-on-deploy risk are in `SECURITY_REVIEW.md` (H1, M8).
