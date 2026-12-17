# Security

Enforce access on the server. Hiding a button is not authorization.

## Access

- `@login_required` plus an explicit role check for every business view. Reuse `common.permissions` helpers; add a new helper when a module needs its own roles.
- Keep Django CSRF protection on every state-changing form.
- Validate with forms and model constraints. Do not trust query-string filters or hidden fields for prices or ownership.
- Treat superuser as staff administration, not as a bypass that skips audit of financial changes.

## Secrets

Never print, commit, or paste secret keys, database URLs, passwords, tokens, or student records. `.env` stays untracked. `.env.example` contains placeholders only.

Do not connect to production Neon, run destructive SQL, or deploy. Automated tests use `config.settings.test` only. `python manage.py test` with local settings can open the Neon host in `DATABASE_URL`; do not use that path.

## Data

Student, employee, and payment data is confidential. List views should select only the columns the screen needs. Do not log full mobile numbers or payment payloads.

Role checks that exist today are enquiry-specific. Dashboard and the admissions placeholder are login-only. New screens must not copy that gap.

Report a suspected secret in the repo by file path only. Do not reproduce the value.
