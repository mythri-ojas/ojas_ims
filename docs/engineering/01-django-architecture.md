# Django Architecture

Keep a modular monolith. Do not add a Django app or restructure folders unless that change is approved. Proposed layout improvements are in `docs/ARCHITECTURE_BASELINE.md`; do not apply them opportunistically.

## Boundaries

- Views handle HTTP: auth, status codes, redirects, and template context.
- ModelForms validate input. Put cross-field rules in `clean()`.
- Multi-step writes (follow-up plus enquiry update, payment plus receipt, admission plus fee) go through a service function wrapped in `transaction.atomic`.
- Reuse `common/` for shared choices, validators, pagination, and permission helpers.
- Use named URL patterns and `{% url %}`. Do not hardcode paths.

```python
# Prefer this for a related write
with transaction.atomic():
    follow_up.save()
    apply_follow_up(enquiry, follow_up)
```

## Data

- Persistent data belongs in models. Do not store business records in the session, JavaScript, or templates.
- Use `Decimal` for money. Do not use `float`.
- Prefer `select_related` / `prefetch_related` on list and detail queries.
- Add backward-compatible migrations only. Never edit or delete migrations that already exist.
- `accounts.User` stays the user model. Roles already defined: Administrator, Manager, Finance, Counsellor, Coordinator, Director, Receptionist.

## Settings

- Shared settings: `config/settings/base.py`
- Local: `config/settings/local.py`
- Production: `config/settings/production.py`
- Tests: `config/settings/test.py` (in-memory SQLite)

Do not point tests at Neon. Do not change production settings as part of a feature unless that task is the deployment task.
