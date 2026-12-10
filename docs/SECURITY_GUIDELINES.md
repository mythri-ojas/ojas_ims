# Security Guidelines

Findings below come from reading the repository. No secret values are included. No database was opened for this task.

## Authentication

- Custom user model `accounts.User` with Django’s password hashers.
- Password validators (P021-B1): minimum length **15**, maximum **256**, common/numeric/similarity checks. Legacy shorter hashes still authenticate; validators apply when setting a new password.
- App login: `OjasLoginView` + throttled form. Admin login uses the same throttle policy.
- Login rate limiting: DB-backed `LoginThrottle` (5 failures / 15 minutes per username; higher client-key cap against lockout abuse). No permanent automatic lockout. Do not trust `X-Forwarded-For` unless explicitly configured.
- Session policy: HttpOnly + SameSite=Lax + 12h cookie age in base; idle **30 minutes** and absolute **12 hours** via `AuthenticationSessionMiddleware`; inactive/deactivated sessions flushed so reactivation cannot restore them.
- Logout is POST + CSRF (GET returns 405). No remember-me in R1.
- `LOGIN_URL`, `LOGIN_REDIRECT_URL`, and `LOGOUT_REDIRECT_URL` are set in `config/settings/base.py`.
- Production sets `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, a proxy SSL header, nosniff, a same-origin referrer policy, and `X_FRAME_OPTIONS = "DENY"`.
- Local settings force `DEBUG = True` and hosts `127.0.0.1` and `localhost`.

## Authorization

Enquiry views check roles with `common.permissions.role_required` after login. Finance is view-only. Converted and Closed statuses are limited to Admin, Manager, and Director. Superusers are treated as Admin by `get_user_role`.

Gaps tracked under P021 findings (remediation not performed in P021-A):

- `core.views.dashboard` remains login-only and can show candidate names and mobile numbers (**F-AUTHZ-01**).
- `admissions.views.admission_list` now uses `@role_required(can_view_admissions)` (earlier guideline note was stale).
- Django admin remains available to staff users. Role on `User` does not by itself grant or remove admin access; `is_staff` does (**F-ADM-01**).

New views need a server-side check even when the sidebar hides the link. See `docs/P021_SECURITY_FINDINGS_REGISTER.md`.

## CSRF and input

`CsrfViewMiddleware` is enabled. Enquiry and logout forms send the CSRF token. Keep that on every POST.

Mobile numbers use `validate_indian_mobile`. Forms strip names and reject short names. Status choices are filtered by role and checked again in `clean_status`.

Do not accept a fee, discount, or receipt number from a hidden field without server validation.

## Secrets and files

- `.gitignore` ignores `.env`, `.env.*` except `.env.example`, virtualenvs, `db.sqlite3`, `media/`, and `staticfiles/`.
- `.env.example` has placeholders only.
- `base.py` reads a local `.env` when the file exists. Production should receive variables from the host, not from a committed env file.
- `render.yaml` marks `DJANGO_SECRET_KEY` as generated and `DATABASE_URL` as dashboard-only (`sync: false`). Do not paste either into git, chat, or docs.
- If a real secret appears in a file, report the path and rotate it. Do not copy the value into a task report.

## Database

- Runtime data is PostgreSQL through `DATABASE_URL`.
- Tests must use `config.settings.test` (in-memory SQLite).
- Do not run management commands against production unless the user explicitly approves that environment.
- `build.sh` runs `migrate --noinput` and `collectstatic`. `render.yaml` sets `autoDeploy: true`. A push that Render builds can migrate the database attached to that service. The README says the build script does not migrate. Trust the script, and do not rely on an accidental deploy.
- The course seed’s reverse operation deletes seeded course names. Do not reverse it on a database that has enquiries; `Course` is protected by those foreign keys, and a reverse would be destructive even if it fails.

## Financial and personal data

Student and payer details are confidential. Future payment rows are not hard-deleted. Corrections need an approved reversal or audit event.

Enquiry codes are generated with `Max()` plus one. Two simultaneous creates can collide on the unique constraint. That is an integrity issue to fix under an approved change, not by disabling the unique constraint.

Render’s free filesystem is ephemeral. Do not store student documents only on local `MEDIA_ROOT` and expect them to survive a restart.

## Dependencies and front-end supply chain

Bootstrap CSS and JavaScript and Bootstrap Icons load from jsDelivr in `templates/layouts/base.html`. The prototype does the same. There is no Content-Security-Policy header. Vendoring assets is a later hardening step (`DECISION_LOG.md` P8).

`django-debug-toolbar` is listed for local installs and is not enabled in settings. Do not enable it in production.

## Operational rules for engineering tasks

- Do not print environment variables or connection strings.
- Do not add production credentials to settings files.
- Do not deploy, and do not run `migrate` against a host database, unless the user asks for that specific action.
