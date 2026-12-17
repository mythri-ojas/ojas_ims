# Folder Structure Review

OjasIMS-R1-P002. No directories were created or moved.

## What each top-level directory is for

| Path | Purpose | State |
| --- | --- | --- |
| `apps/` | Django applications | Mixed: working, partial, and empty scaffolds |
| `apps/accounts/` | Custom user and admin | Working. No views of its own. |
| `apps/core/` | Dashboard | View and template only |
| `apps/courses/` | Course master | Model, admin, migrations. Stub `views.py` and `tests.py`. |
| `apps/enquiries/` | Enquiry workflow | Models, forms, views, templates, tests, migration |
| `apps/batches/` | Future batches | Scaffold files only |
| `apps/admissions/` | Future admissions | Placeholder view, URL, and template. Empty model. |
| `apps/finance/` | Future money | Scaffold only |
| `apps/certificates/` | Future certificates | Scaffold only |
| `apps/reports/` | Future reports | Scaffold only |
| `apps/audit/` | Future audit | Scaffold only |
| `common/` | Shared choices, validators, pagination, enquiry permissions | Used. No `__init__.py`. |
| `config/` | Settings, root URLs, WSGI, ASGI | Working |
| `templates/` | Base layout, sidebar, topbar, login | Partial UI |
| `static/css/` | `base.css` only | Early theme, not design tokens |
| `static/images/branding/` | Official logo file | Present, untracked, unused by templates |
| `docs/` | Project docs and `reference/frontend_v2/` | Documentation. Prototype is reference only. |
| `requirements/` | base, local, production, test pins | Working |
| `media/` | Uploads | Configured. Gitignored. No file fields yet. |
| `docs/engineering/` | Engineering guidelines | Maintained with the codebase |

Root files: `manage.py`, `requirements.txt`, `build.sh`, `render.yaml`, `pytest.ini`, `README.md`, `.env.example`, `.gitignore`.

There is no `services/` tree, no `selectors/` tree, no `static/fonts/`, no `static/js/`, and no `templates/components/` directory. Enquiry follow-up writes are functions in `apps/enquiries/views.py`.

## Target shape

Keep the current apps. Add files only when a task needs them.

```text
ojas_ims/
├── apps/<existing apps>/
│   ├── services.py          # only when one action writes several models
│   ├── tests/               # when an app gains behavior
│   └── templates/<app>/
├── common/
├── config/
├── templates/
│   ├── layouts/base.html
│   └── includes/            # page header, KPI, empty state, when UI work starts
├── static/
│   ├── css/tokens.css       # approved variables, when UI work starts
│   ├── css/base.css
│   ├── fonts/               # licensed WOFF2, when UI work starts
│   ├── js/                  # shared behavior, when needed
│   └── images/branding/mythri-ojas-logo.jpg
├── docs/
└── docs/reference/frontend_v2/
```

Module CSS and JavaScript can live in `apps/<app>/static/` later if a screen needs them. Do not add that tree for the shell task if `static/css/` is enough.

## Proposed changes

| Change | Class | Why | Impact if done now |
| --- | --- | --- | --- |
| Leave app packages, URLs, and migrations where they are | Not required to change | Imports and routes already work. Tests pass. | Moving them would break imports and is out of scope. |
| Add `static/css/tokens.css` and load it from the base layout | Recommended | One place for the approved palette when the layout task starts | None until that task. Do not add it in this review. |
| Add `static/fonts/` for Plus Jakarta Sans and Inter | Recommended | The design system asks for locally hosted WOFF2 | License files must be real fonts, not generated stand-ins. |
| Add shared includes under `templates/includes/` | Recommended | Enquiry and dashboard repeat card and alert markup | Do it with the layout task so current pages are updated together. |
| Add `apps/<app>/services.py` for the first multi-model write | Recommended | Follow-up already uses `transaction.atomic` inline. Payments will need the same pattern. | Empty files now would be unused scaffolds. |
| Add `common/__init__.py` | Optional | Makes `common` an explicit package | No behavior change. Do it when `common/` is next edited. |
| Add `static/js/` | Optional | There is no project JavaScript file today. Enquiry pages use small inline scripts to reopen modals. | Moving those scripts is a template change for a later UI task. |
| New `faculty` app | Optional until approved | Boundary recommendation in `ARCHITECTURE_BASELINE.md` | Creating it now violates the “no new apps” rule and the pending decision B4. |
| New `students` app | Not required | Admissions can own the person fields | Extra app and joins without a proven need |
| New branding or settings app | Not required | Logo is a static file. Institute text can live in `core`. | Splits a small configuration |
| Move expenses into `reports` | Not required | Reports should query `finance` | Would put transactions in a read-model app |
| Restructure `enquiries` into services and selectors now | Not required | The module works and is tested | Unrelated refactor |
| Commit or relocate the prototype | Not required for structure | It is already under `docs/reference/` | Serving it as static media would publish demo data. Keep it as documentation. |

No change in this table is mandatory before the responsive layout task. The mandatory part of that later task is to edit the existing layout files, not to relocate the project.
