# P023-A Render and Neon Deployment Guide

**Status:** Deployment configuration prepared. Not pushed, migrated, or deployed.  
**Human business acceptance:** PENDING REVIEW  
**Operational production readiness:** Not established  
**Deployment authorization:** Not granted for live operational use  

## Existing architecture

OjasIMS is a Django 5.2 application served by Gunicorn. Production settings are `config.settings.production`. WSGI entry point is `config.wsgi:application`. Static files are collected into `staticfiles/` and served by WhiteNoise. The database is selected only from `DATABASE_URL`. The intended hosted validation target is the existing GitHub repository, the existing Neon PostgreSQL database, and Render Free Tier.

## Exact Render configuration

| Item | Value |
| --- | --- |
| Service | `ojas-ims`, free plan |
| Branch for initial hosted validation | `feature_1` |
| Auto deploy | Disabled |
| Build command | `bash build.sh` |
| Start command | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120` |
| Health check path | `/health/live/` |
| Settings module | `config.settings.production` |
| Python | `3.13.9` |

`build.sh` installs `requirements.txt` and runs `collectstatic`. It does not migrate the database.

## Environment variable names

Set these on the Render service. Do not commit values.

| Name | Purpose |
| --- | --- |
| `PYTHON_VERSION` | Runtime version |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_DEBUG` | Must remain `False` |
| `DJANGO_SECRET_KEY` | Strong secret from the environment |
| `DATABASE_URL` | Existing Neon connection string, entered in the dashboard |
| `DJANGO_ALLOWED_HOSTS` | Render hostname without scheme |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Render HTTPS origin |
| `PRIVATE_STORAGE_DURABLE` | Remain `False` until durable storage exists |
| `PRIVATE_UPLOADS_ENABLED` | Remain `False` until durable storage exists |
| `RECEIPT_ISSUANCE_ENABLED` | Remain `False` |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | Remain `False` |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` | Remain `False` |
| `DATABASE_CONN_MAX_AGE` | Optional; production default is 60 seconds |
| `AUTH_TRUST_X_FORWARDED_FOR` | Optional; production default trusts the Render proxy |
| `AUTH_TRUSTED_PROXY_COUNT` | Optional; production default is 1 |
| `SECURE_HSTS_SECONDS` | Optional; staged default remains 300 |
| `RENDER_EXTERNAL_HOSTNAME` | Provided by Render; added to hosts and CSRF origins when present |

Production refuses a missing database URL, a non-PostgreSQL engine, and an insecure SSL mode. If `sslmode` is absent, production requires `sslmode=require`.

## Neon backup and controlled migration

Do not run this procedure during P023-A.

1. Confirm the Render `DATABASE_URL` points at the intended existing Neon database. Do not print the value.
2. Create a Neon backup or branch snapshot before any schema change.
3. Record the current migration state with `python manage.py showmigrations --settings=config.settings.production` from a controlled operator session.
4. Review pending migrations. Do not reset, flush, or seed synthetic UAT data into Neon.
5. Apply migrations once with `python manage.py migrate --noinput --settings=config.settings.production`.
6. Confirm the schema ends at the expected application migrations, including `finance.0023` and `accounts.0002`.
7. If migration fails, stop the service, restore the backup or snapshot, and do not retry against a partially understood schema.

## Deployment steps

These steps belong to the next authorized execution stage.

1. Review the local P023-A checkpoint on `feature_1`.
2. Push `feature_1` only after explicit authorization. Do not merge into `main` and do not force push.
3. Create or update the Render web service from `render.yaml`, selecting branch `feature_1`.
4. Enter `DATABASE_URL` in the Render dashboard.
5. Confirm allowed hosts and CSRF origins match the actual Render hostname.
6. Take the Neon backup, then run the controlled migration procedure.
7. Deploy the service manually.
8. Confirm `/health/live/` returns `{"status":"ok"}`.

## Live verification

After hosted validation is authorized, check:

- HTTPS redirect and secure cookies.
- Login page and static assets.
- Health endpoint.
- `DEBUG` remains false.
- Operational receipt issuance remains unavailable.
- Fee schedule activation remains unavailable.
- Private attachment upload is refused.
- Ordinary expense submission still requires a missing-document reason when no file is attached.
- Already-paid expenses still require payment proof and cannot be submitted while uploads are unavailable.

## Rollback

1. Stop the Render service or redeploy the previous successful commit.
2. If a migration changed schema incompatibly, restore the Neon backup or snapshot taken before migration.
3. Do not roll back by deleting operational records.
4. Keep receipt issuance and private uploads disabled after rollback.

## Free-tier limitations

Render Free Tier can sleep, has an ephemeral filesystem, and is suitable for hosted validation only. Local uploads would not survive restarts, so operational private uploads stay disabled. Neon Free Tier connection and storage limits still apply. No additional infrastructure is purchased by this preparation.

## Private storage restriction

Expense attachments use private filesystem storage and authorized download views. Production disables new uploads unless durable storage is explicitly configured. Existing download authorization is unchanged. Files are not given public URLs. Already-paid organization expenses still require payment proof and cannot bypass that requirement.

## Financial cutover

Operational MOT issuance stays disabled in production settings. External register verification stays false. Synthetic issuance stays false in production. Operational fee schedule activation remains fail-closed. Approval, reversal, and Centre authorization rules are unchanged.

## Remaining production blockers

| ID | Status | Relevance |
| --- | --- | --- |
| PB-01 | OPEN | PostgreSQL concurrency and query verification remain required before operational production use |
| PB-02 | OPEN | Durable private storage is not provisioned; uploads remain restricted |
| PB-03 | OPEN | Deployed HTTPS and trusted proxy behavior still need live verification |
| PB-04 | OPEN | Deployed HSTS still needs live verification |
| PB-05 | OPEN | Production log shipping and monitoring are not established |
| PB-06 | OPEN | Database backup and restore are not yet drilled |
| PB-07 | OPEN | Private file backup and restore remain pending with durable storage |
| PB-08 | OPEN | External MOT register verification and operational cutover remain pending |
| PB-09 | OPEN | Human business acceptance remains PENDING REVIEW |
| PB-10 | OPEN | Explicit deployment authorization for operational use is not granted |
| PB-11 | OPEN | Dependency continuous monitoring remains a soft blocker |

Initial hosted validation can proceed only after the next authorized push, backup, migration, and deploy stage. Operational production readiness remains blocked by the open items above.
