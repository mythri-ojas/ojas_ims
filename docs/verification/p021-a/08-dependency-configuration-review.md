# 08 — Dependency & Configuration Review

## Pinned runtime (`requirements/base.txt`)

| Package | Pin |
| --- | --- |
| Django | 5.2.17 |
| gunicorn | 26.2.0 |
| whitenoise | 6.8.2 |
| pillow | 13.0.0 |
| reportlab | 5.1.3 |
| psycopg2-binary | 2.9.13 |
| django-environ | 0.14.0 |
| asgiref | 3.12.1 |
| sqlparse | 0.6.0 |
| typing_extensions | 4.16.0 |
| tzdata | 2026.4 |

Installed Django/pillow/reportlab/gunicorn/whitenoise versions matched pins at audit time.

## pip-audit

Executed against `requirements/base.txt` on 2026-12-06:

**No known vulnerabilities found** (exit 0).

This is a point-in-time result — continuous monitoring still required (**F-DEP-01** process).

## Secrets

- `.gitignore` ignores `.env` / media / sqlite.
- `.env.example` placeholders only (not opened `.env`).
- `SECRET_KEY` / DB from environment.
- No secret values reproduced in docs.

## Settings modules

`base` / `local` / `test` / `production` separation verified. Test clears production DB risk when `DATABASE_URL` emptied for pytest.

Additional verified configuration notes (configuration inventory):

- Production: SSL redirect, secure session/CSRF cookies, nosniff, referrer same-origin, XFO DENY.
- Production: **no** `SECURE_HSTS_*` (**F-HDR-02**).
- Project-wide: **no** `LOGGING` dict (**F-LOG-01**).
- `create_official_receipt` relies on caller gating via `record_payment` (**F-FIN-02** informational).
- WSGI default settings module: `config.settings.production`.
