# P021-B6 — Dependency Security Register

## Direct pins (`requirements/base.txt`)

| Package | Version |
| --- | --- |
| Django | 5.2.17 |
| gunicorn | 26.2.0 |
| whitenoise | 6.8.2 |
| reportlab | 5.1.3 |
| pillow | 13.0.0 |
| psycopg2-binary | 2.9.13 |
| django-environ | 0.14.0 |

Frontend CDN (not Python): Bootstrap 5.3.3 + Bootstrap Icons 1.11.3 via jsDelivr (P8 residual).

## Assessment (point-in-time)

- `python -m pip check`: No broken requirements.
- `python -m pip_audit -r requirements/base.txt`: **No known vulnerabilities found**.
- Continuous CVE monitoring process remains **F-DEP-01** process gap (not closed by one scan).
