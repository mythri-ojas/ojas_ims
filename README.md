# OjasIMS --- Ojas Institute Management System

**Mythri Ojas Technologies Pvt Ltd**\
**Project status:** Active development · Local application working ·
GitHub connected · Render deployment verification pending

OjasIMS is a modular Django web application for managing institute
operations, beginning with the Ananthapur training centre. The goal is
to replace disconnected enquiry and administrative spreadsheets with a
centralized, role-aware system.

> **Deployment note:** The local login/logout, dashboard, Enquiry and
> Admissions navigation pages are working. The current dashboard values
> are placeholders, and the full business workflows are not yet
> implemented. A successful production deployment has not been verified.

## Technology stack

  -----------------------------------------------------------------------
  Layer                               Technology
  ----------------------------------- -----------------------------------
  Backend                             Python, Django 5.2

  Frontend                            Django templates, HTML, CSS,
                                      Bootstrap 5, JavaScript

  Database                            Neon PostgreSQL (development
                                      branch)

  Authentication                      Django authentication with custom
                                      `accounts.User` model

  Source control                      Git and private GitHub repository

  Hosting (preview)                   Render web service, Gunicorn

  Static assets                       Django staticfiles, WhiteNoise

  Configuration                       `django-environ`, environment
                                      variables
  -----------------------------------------------------------------------

## Planned Release 1 scope

-   Enquiries and follow-up history
-   Admissions and student records
-   Courses and batches
-   Fees, payments and receipts
-   Certificates
-   Expenses and daily closing
-   Reports and dashboard
-   Users, roles and audit trail

**Out of scope for Release 1:** Attendance, faculty login, HR/payroll,
LMS, online exams, accounting/GST integrations, mobile app, and
automated WhatsApp/SMS/email.

### Key business rules

-   Admission cancellation is restricted to the Director.
-   Receipt numbers continue sequentially using the `MOT` prefix (e.g.,
    `MOT1464`, `MOT1465`).
-   After any payment against an admission, changes to the agreed fee
    require approval and an audit record.
-   An enquiry can have multiple follow-ups; direct admissions without
    an enquiry are supported in the planned workflow.
-   Accountant access requires an authenticated OjasIMS account.

These are **requirements**, not a claim that every rule has already been
implemented.

## Repository structure

``` text
ojas_ims/
├── apps/
│   ├── accounts/
│   ├── core/
│   ├── courses/
│   ├── batches/
│   ├── enquiries/
│   ├── admissions/
│   ├── finance/
│   ├── certificates/
│   ├── reports/
│   └── audit/
├── common/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   └── production.py
│   ├── urls.py
│   └── wsgi.py
├── templates/
│   ├── layouts/
│   ├── includes/
│   └── registration/
├── static/
├── media/
├── docs/
├── tests/
├── requirements.txt
├── build.sh
├── render.yaml
├── manage.py
├── .env.example
└── README.md
```

Some files and folders above represent the intended project layout;
verify their presence in your checkout.

## Prerequisites

-   Python version compatible with Django 5.2 (Python 3.13 recommended
    for the documented Render setup)
-   Git
-   VS Code or another code editor
-   Neon PostgreSQL project and development database connection string

## Local setup --- Windows PowerShell

### 1. Clone the private repository

``` powershell
git clone https://github.com/mythri-ojas/ojas_ims.git
cd ojas_ims
```

You must have access to the private GitHub repository.

### 2. Create and activate a virtual environment

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

``` powershell
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root. Use `.env.example` as a
template if available.

``` dotenv
DJANGO_SECRET_KEY=replace-with-a-new-random-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DATABASE_URL=postgresql://USER:PASSWORD@HOST/neondb?sslmode=require
```

Generate a secret key locally:

``` powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Replace all placeholders. **Never commit `.env` or publish a real
database connection string.** If a secret was exposed, rotate it.

### 5. Select local settings and check Django

``` powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.local"
python manage.py check
```

### 6. Apply migrations

First inspect the database and migration status:

``` powershell
python manage.py showmigrations
```

Apply pending migrations only to the intended **Neon development
database**:

``` powershell
python manage.py migrate
```

The repository uses a custom user model. Do not switch `AUTH_USER_MODEL`
after migrations have been applied.

### 7. Create an administrator (if needed)

``` powershell
python manage.py createsuperuser
```

Do not create or share a superuser account unnecessarily when using an
existing shared development database.

### 8. Run the application

``` powershell
python manage.py runserver
```

Local URLs:

  Page           URL
  -------------- ---------------------------------------
  Dashboard      http://127.0.0.1:8000/
  Login          http://127.0.0.1:8000/accounts/login/
  Enquiries      http://127.0.0.1:8000/enquiries/
  Admissions     http://127.0.0.1:8000/admissions/
  Django Admin   http://127.0.0.1:8000/admin/

Protected pages require authentication.

## Database configuration

The shared Django settings read `DATABASE_URL` through `django-environ`:

``` python
DATABASES = {
    "default": env.db("DATABASE_URL"),
}
```

The development database is hosted on **Neon PostgreSQL** (`neondb`).
Local development and the initial Render preview may point to the same
development branch. Avoid applying experimental migrations or
destructive data changes without coordination and backups.

## Deployment --- Render preview

The intended deployment uses a Render Blueprint from the repository's
`main` branch.

### Deployment files

-   `requirements.txt` --- Python dependencies
-   `build.sh` --- installs packages and runs `collectstatic`
-   `render.yaml` --- declares the Render service, build/start commands
    and environment variable requirements
-   `config/wsgi.py` --- Gunicorn WSGI entry point
-   `config/settings/production.py` --- production settings

Typical commands:

``` bash
# Build
bash build.sh

# Start (executed by Render)
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
```

### Render configuration

1.  Push committed code to GitHub.
2.  Open the Render dashboard and choose **New → Blueprint**.
3.  Connect the private repository `mythri-ojas/ojas_ims`.
4.  Select branch `main` and the root `render.yaml` file.
5.  Review service name, plan, runtime, build and start commands.
6.  Enter the **Neon development** `DATABASE_URL` securely when
    prompted.
7.  Confirm the Render hostname in `DJANGO_ALLOWED_HOSTS` and
    `DJANGO_CSRF_TRUSTED_ORIGINS`.
8.  Apply the Blueprint and inspect build/runtime logs.
9.  Verify login, logout, dashboard, Enquiry, Admissions and static
    assets at the assigned HTTPS URL.

Required configuration includes:

  Variable                        Value
  ------------------------------- -------------------------------------------
  `DJANGO_SETTINGS_MODULE`        `config.settings.production`
  `DJANGO_SECRET_KEY`             Secure generated secret (never committed)
  `DATABASE_URL`                  Neon development connection string
  `DJANGO_ALLOWED_HOSTS`          Actual Render hostname, without scheme
  `DJANGO_CSRF_TRUSTED_ORIGINS`   Actual Render HTTPS origin
  `DJANGO_DEBUG`                  `False`

**Migrations:** The documented `build.sh` does not run `migrate`. Review
and apply pending migrations to the correct Neon database separately
before testing code that depends on them.

**Important:** Render Free is for previews and development. Its
filesystem is ephemeral and the service can sleep. Do not rely on it for
live institute payments, receipts or uploaded student documents. Use
persistent private media storage and an appropriate production hosting
plan before launch.

## Development workflow

``` powershell
# After making and testing changes:
python manage.py check
python manage.py test

git status
git add .
git commit -m "Describe the completed change"
git push origin main
```

For model changes:

``` powershell
python manage.py makemigrations
python manage.py showmigrations
python manage.py migrate
```

Review and commit generated migration files. For team work, prefer
feature branches and pull requests rather than pushing unreviewed
changes directly to `main`.

## Security and production readiness

-   Never commit `.env`, private documents, database passwords or secret
    keys.
-   Use `DEBUG=False` and secure HTTPS cookies on Render.
-   Keep development and production Neon branches separate.
-   Enforce role-based access and audit-sensitive actions.
-   Test database backups and restoration.
-   Use persistent private storage for uploaded student documents.
-   Validate receipt sequencing, fee-change approvals and admission
    cancellation controls.
-   Review Django deployment checks and monitor errors before production
    launch.

## Troubleshooting

  -----------------------------------------------------------------------
  Symptom                             Check
  ----------------------------------- -----------------------------------
  `ModuleNotFoundError`               Package present in
                                      `requirements.txt`

  `DisallowedHost`                    `DJANGO_ALLOWED_HOSTS`

  CSRF failure                        HTTPS URL, trusted origins and
                                      secure cookies

  Database connection failure         Neon branch, credentials and
                                      `DATABASE_URL`

  Missing database table              Migration status and database
                                      target

  `TemplateDoesNotExist`              Shared template directories and app
                                      templates

  Missing CSS/JS                      `collectstatic`, WhiteNoise and
                                      build logs

  Startup failure                     Gunicorn command and Render logs
  -----------------------------------------------------------------------

## Current milestone

-   **Completed locally:** Django project, Neon connection, custom
    authentication, Django Admin, shared Bootstrap layout, dashboard,
    Enquiry and Admissions navigation pages.
-   **Completed:** Git initialization, private GitHub connection and
    code push.
-   **In progress:** Render Blueprint setup and live deployment
    verification.
-   **Next development work:** Implement actual Enquiry, Follow-up and
    Admissions data models, forms, validation and role-aware workflows.

## Documentation

-   [Django 5.2](https://docs.djangoproject.com/en/5.2/)
-   [Neon](https://neon.com/docs)
-   [Git](https://git-scm.com/book/en/v2)
-   [GitHub](https://docs.github.com/)
-   [Render Django deployment](https://render.com/docs/deploy-django)

------------------------------------------------------------------------

**Project:** OjasIMS --- Ojas Institute Management System\
**Organization:** Mythri Ojas Technologies Pvt Ltd\
**Initial deployment target:** Ananthapur institute
