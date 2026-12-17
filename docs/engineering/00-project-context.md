# OjasIMS Project Context

OjasIMS (Ojas Institute Management System) is an existing Django monolith owned by Mythri Ojas Technologies Pvt Ltd. Do not recreate the project.

## Stack to preserve

- Python, Django 5.2 series (pinned in `requirements/base.txt`; do not upgrade unless asked)
- Django templates, HTML5, CSS3, Bootstrap 5, Bootstrap Icons, vanilla JavaScript
- Django Forms / ModelForms, Django ORM, PostgreSQL (Neon)
- Gunicorn, WhiteNoise, Render
- Custom user model: `accounts.User` (`AUTH_USER_MODEL`)

Do not add React, Angular, Vue, Tailwind, Django REST Framework, or a new framework without explicit approval.

## Source of truth

- Working Django code is the implementation.
- `docs/reference/frontend_v2/` is the functional and visual prototype only.
- Do not copy prototype `localStorage`, demo records, sample fees, or client-side financial calculations into Django.
- If the prototype and Django disagree, document the conflict and wait for approval. See `docs/DECISION_LOG.md`.

## Scope

- One approved feature at a time. Stop and wait before the next feature.
- Do not commit, push, or deploy unless the user explicitly asks.
- Do not connect to or change the production database.
- Do not delete migrations, reset databases, or change `AUTH_USER_MODEL`.
- Certificate work and any feature beyond an approved task stay out of scope.

## Apps already present

`accounts`, `core`, `courses`, `enquiries`, `batches`, `admissions`, `finance`, `certificates`, `reports`, `audit`, plus shared `common/`. Verify code before assuming a module is finished. Status lives in `docs/DEVELOPMENT_STATUS.md`.
