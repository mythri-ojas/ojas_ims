# OjasIMS — Ojas Institute Management System

**A product of Mythri Ojas Technologies Private Limited**

**Developed and maintained by Mythri Ojas Technologies Private Limited.**

**Website:** https://mythriojas.com

OjasIMS — Institute Management System for managing enquiries, admissions, academic operations, student finance, expenses, faculty compensation and management reporting.

OjasIMS is a modular Django application for institute operations. It replaces disconnected enquiry and administration spreadsheets with a centralized, role-aware system.

> **Note:** Release 1 application workflows are implemented for controlled hosted validation. Operational receipt issuance, fee-schedule activation, and private document uploads remain restricted until separately authorized. Production deployment has not been fully verified.

## Technology stack

| Layer | Technology |
| --- | --- |
| Backend | Python, Django 5.2 |
| Frontend | Django templates, HTML, CSS, Bootstrap 5, JavaScript |
| Database | Neon PostgreSQL |
| Auth | Django auth with custom `accounts.User` model and roles |
| Hosting (preview) | Render web service, Gunicorn |
| Static files | Django staticfiles + WhiteNoise |
| Config | `django-environ`, environment variables |

## Planned Release 1 scope

- Enquiries and follow-up history
- Admissions and student records
- Courses and batches
- Fees, payments, and receipts
- Certificates
- Expenses and daily closing
- Reports and dashboard
- Users, roles, and audit trail

**Out of scope for Release 1:** Attendance, faculty login, HR/payroll, LMS, online exams, accounting/GST integrations, mobile app, and automated WhatsApp/SMS/email.

### Key business rules

- Admission cancellation is restricted to the Director.
- Receipt numbers continue sequentially with the `MOT` prefix (e.g. `MOT1464`, `MOT1465`).
- After any payment against an admission, agreed-fee changes need approval and an audit record.
- An enquiry can have multiple follow-ups; direct admissions without an enquiry are supported in the planned workflow.
- Accountant access requires an authenticated OjasIMS account.

These are requirements — not a claim that every rule is already implemented.

## Repository structure

```text
ojas_ims/
├── apps/
│   ├── accounts/       # Custom user model and roles
│   ├── core/           # Dashboard
│   ├── courses/
│   ├── batches/
│   ├── enquiries/
│   ├── admissions/
│   ├── finance/
│   ├── certificates/
│   ├── reports/
│   └── audit/
├── common/             # Shared helpers (choices, validators, etc.)
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   ├── production.py
│   │   └── test.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── templates/
│   ├── layouts/
│   ├── includes/
│   └── registration/
├── static/
├── media/
├── requirements/
├── requirements.txt
├── build.sh
├── render.yaml
├── manage.py
├── .env.example
└── README.md
```

## Prerequisites

- Python 3.13 recommended (matches the Render `PYTHON_VERSION` setting)
- Git
- Access to the private GitHub repository
- Neon PostgreSQL database connection string

## Local setup (Windows PowerShell)

### 1. Clone the repository

```powershell
git clone https://github.com/mythri-ojas/ojas_ims.git
cd ojas_ims
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` (or create `.env` in the project root):

```dotenv
DJANGO_SECRET_KEY=replace-with-a-new-random-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DATABASE_URL=postgresql://USER:PASSWORD@HOST/neondb?sslmode=require
```

Generate a secret key:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

**Never commit `.env` or real database credentials.**

### 5. Check the project

`manage.py` defaults to `config.settings.local`.

```powershell
python manage.py check
```

### 6. Apply migrations

```powershell
python manage.py showmigrations
python manage.py migrate
```

This project uses a custom user model (`AUTH_USER_MODEL = accounts.User`). Do not change it after migrations have been applied.

### 7. Create an administrator

```powershell
python manage.py createsuperuser
```

### 8. Run the server

```powershell
python manage.py runserver
```

| Page | URL |
| --- | --- |
| Dashboard | http://127.0.0.1:8000/ |
| Login | http://127.0.0.1:8000/accounts/login/ |
| Enquiries | http://127.0.0.1:8000/enquiries/ |
| Admissions | http://127.0.0.1:8000/admissions/ |
| Django Admin | http://127.0.0.1:8000/admin/ |

Protected pages require authentication.

## User roles

The custom `accounts.User` model supports these roles:

- Administrator
- Manager
- Finance
- Counsellor
- Coordinator
- Director
- Receptionist

Role-based permissions will be enforced as workflows are implemented.

## Database

Django reads `DATABASE_URL` through `django-environ`:

```python
DATABASES = {
    "default": env.db("DATABASE_URL"),
}
```

Development uses a Neon PostgreSQL branch. Coordinate before applying experimental or destructive migrations on a shared development database.

## Deployment (Render preview)

Deployment is configured for Render via Blueprint from the `main` branch.

### Deployment files

- `requirements.txt` — Python dependencies
- `build.sh` — installs packages and runs `collectstatic`
- `render.yaml` — service definition, build/start commands, env vars
- `config/wsgi.py` — Gunicorn entry point
- `config/settings/production.py` — production settings

Typical commands:

```bash
# Build
bash build.sh

# Start (Render)
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
```

### Render setup checklist

1. Push committed code to GitHub.
2. In Render, choose **New → Blueprint**.
3. Connect `mythri-ojas/ojas_ims` and select branch `main`.
4. Confirm `render.yaml` settings.
5. Set the Neon development `DATABASE_URL` securely.
6. Confirm `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` match the Render hostname.
7. Deploy and verify login, dashboard, Enquiry, Admissions, and static assets.

| Variable | Value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_SECRET_KEY` | Secure generated secret |
| `DATABASE_URL` | Neon connection string |
| `DJANGO_ALLOWED_HOSTS` | Render hostname (no scheme) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Render HTTPS origin |
| `DJANGO_DEBUG` | `False` |

`build.sh` does **not** run `migrate`. Apply migrations to the correct Neon database separately when needed.

Render Free is for previews only. The filesystem is ephemeral and the service can sleep. Do not use it for live payments, receipts, or student document uploads.

## Development workflow

```powershell
python manage.py check
python manage.py test

git status
git add .
git commit -m "Describe the completed change"
git push origin main
```

For model changes:

```powershell
python manage.py makemigrations
python manage.py showmigrations
python manage.py migrate
```

Prefer feature branches and pull requests for team work.

## Security notes

- Never commit `.env`, secrets, or private documents.
- Keep `DEBUG=False` and secure cookies in production.
- Separate development and production Neon branches.
- Use persistent private storage for uploaded student documents before launch.
- Enforce role-based access and audit sensitive actions.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `ModuleNotFoundError` | Package listed in `requirements.txt` and venv activated |
| `DisallowedHost` | `DJANGO_ALLOWED_HOSTS` |
| CSRF failure | Trusted origins and HTTPS cookie settings |
| Database connection failure | Neon credentials and `DATABASE_URL` |
| Missing table | Migration status and target database |
| `TemplateDoesNotExist` | Shared `templates/` and app templates |
| Missing CSS/JS | `collectstatic`, WhiteNoise, build logs |

## Current status

- Release 1 covers authentication, enquiries, courses, faculty, batches, admissions, student finance, expenses, faculty compensation, and management reporting.
- Hosted validation configuration is prepared for the existing GitHub repository, Neon PostgreSQL, and Render.
- Human business acceptance remains pending.
- Operational financial activation remains restricted.

## Links

- [Django 5.2](https://docs.djangoproject.com/en/5.2/)
- [Neon](https://neon.com/docs)
- [Render Django deployment](https://render.com/docs/deploy-django)

---

**Project:** OjasIMS — Ojas Institute Management System

**Organization:** Mythri Ojas Technologies Private Limited

**Attribution:** Developed by Mythri Ojas Technologies Private Limited.

**Copyright:** © Mythri Ojas Technologies Private Limited. All rights reserved.
