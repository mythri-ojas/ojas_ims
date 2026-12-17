# OjasIMS Project Context

**Task:** OjasIMS-R1-P001  
**Status of this document:** Baseline written from a read-only repository inspection on 25 November 2026. It separates what the code does today from standards approved for later work.

## Ownership and purpose

| Item | Value |
| --- | --- |
| Product | OjasIMS — Ojas Institute Management System |
| Owner | Mythri Ojas Technologies Pvt Ltd |
| Release | Release 1 |
| Users | Institute management, administrators, managers, counsellors, receptionists, coordinators, and finance staff |
| Application type | Server-rendered web application |

The product replaces disconnected enquiry and administration spreadsheets with one role-aware system for the training centre. The README names the centre Ananthapur. This task names the initial branch Anantapuramu. No git branch with that name exists. See `DECISION_LOG.md`.

## Objectives for Release 1

Deliver institute operations in small, approved increments:

- A consistent, responsive staff interface using the official brand.
- Enquiry capture and follow-up, already started in Django.
- Course and faculty masters, batches, admissions, and fee collection.
- Receipts, dues, later payments, expenses (P018-A/C49 + Category Master P018-B1/B1A C50–C51; expense transactions not started), faculty sharing (P019), and dashboards.
- User administration, audit history, automated tests, and a controlled production deploy.

Attendance, faculty self-service, HR payroll, LMS, online exams, GST filing integrations, a mobile app, and automated WhatsApp, SMS, or email are outside Release 1, as already stated in `README.md`. Certificates exist as an empty app and are not approved for implementation yet.

## Technology stack (verified)

Installed from `requirements/base.txt` (production and local both include this file):

| Package | Pinned version |
| --- | --- |
| Django | 5.2.17 |
| django-environ | 0.14.0 |
| gunicorn | 26.2.0 |
| psycopg2-binary | 2.9.13 |
| whitenoise | 6.8.2 |
| asgiref | 3.12.1 |
| sqlparse | 0.6.0 |

`requirements/local.txt` also pins `django-debug-toolbar==4.4.6`. It is not in `INSTALLED_APPS`. `requirements/test.txt` pins `pytest==8.3.5` and `pytest-django==4.10.0`.

| Concern | Actual configuration |
| --- | --- |
| Settings | `config/settings/base.py`, `local.py`, `production.py`, `test.py` |
| Default settings | `manage.py` uses `config.settings.local` |
| WSGI | `config.wsgi` defaults to `config.settings.production` |
| Database setting | `DATABASE_URL` via django-environ |
| Time zone | `Asia/Kolkata` |
| Static files | `static/` plus WhiteNoise `CompressedStaticFilesStorage` |
| Media | Local filesystem `media/` (ephemeral on Render free) |
| Frontend | Django templates, Bootstrap 5.3.3 and Bootstrap Icons 1.11.3 from jsDelivr, one project CSS file |
| Hosting config | `render.yaml`, `build.sh`, Gunicorn |

Migrations were generated with Django 5.2.18 while the pin is 5.2.17. Do not upgrade as part of ordinary feature work.

The approved UI stack for later work is Django templates, Bootstrap 5, Bootstrap Icons, and vanilla JavaScript. React, Angular, Vue, Tailwind, and Django REST Framework are not approved.

## Functional reference

`docs/reference/frontend_v2/` is a standalone HTML, CSS, Bootstrap, and JavaScript prototype. It is the interaction reference for dashboard, enquiry, follow-up, batch, admission, payment, receipt, expense, faculty allocation, and revenue screens.

It stores data in `localStorage`, ships demonstration records, and calculates money in the browser. Those mechanisms must not be ported. Where the prototype and the Django models disagree, the difference is listed in `DECISION_LOG.md` and needs a business decision before code changes.

## Repository location of this baseline

Inspection branch: `feature_1`, same commit as `develop` (`91c551c`, enquiry module). `main` is behind that commit and does not contain the enquiry work. `docs/` and `static/images/` were untracked at inspection time.

## Related documents

- `ARCHITECTURE_BASELINE.md` — structure and proposed improvements
- `DESIGN_SYSTEM.md` — approved visual standards, not yet applied to templates
- `DEVELOPMENT_ROADMAP.md` — sequence
- `DEVELOPMENT_STATUS.md` — what exists now
- `DECISION_LOG.md` — decisions and open questions
- `TESTING_STRATEGY.md` and `SECURITY_GUIDELINES.md`
- `DEVELOPMENT_WORKFLOW.md`
