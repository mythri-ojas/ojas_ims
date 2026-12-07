# P021 Production Security Checklist (readiness — not authorization)

This checklist supports future production acceptance. **Completing P021-A does not authorize deploy.**

## A. Secrets & config

- [ ] `DJANGO_SECRET_KEY` unique, hosted secret, not in git
- [ ] `DATABASE_URL` hosted only (`sync: false` on Render)
- [ ] `.env` absent from deploy artifacts
- [ ] `DEBUG=False`
- [ ] `DJANGO_ALLOWED_HOSTS` exact production hosts
- [ ] `DJANGO_CSRF_TRUSTED_ORIGINS` includes HTTPS origins
- [ ] `SECURE_SSL_REDIRECT` / proxy SSL header verified behind Render

## B. Cookies / sessions

- [ ] `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` True
- [ ] Confirm HttpOnly + SameSite behavior acceptable
- [ ] Session idle/absolute timeout policy decided
- [ ] Logout invalidates session

## C. Receipt / finance gates

- [ ] `RECEIPT_ISSUANCE_ENABLED` remains False until cutover checklist
- [ ] External MOT register verified before enable
- [ ] `RECEIPT_VOID_INTEGRATION_READY` understood
- [ ] `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` False in production
- [ ] Operational fee ACTIVE activation still fail-closed until approved

## D. Storage

- [x] Application private delivery path (authorized download; no public `.url`) — P021-B5
- [x] Upload allowlist + content sniff + confidential response headers — P021-B5
- [ ] Durable private object storage for attachments (**PENDING** — F-FILE-01 prod)
- [ ] No reliance on ephemeral local `MEDIA_ROOT`
- [ ] Backup encryption + access control for DB and private files

## E. Access

- [ ] Dashboard role authorization remediated (F-AUTHZ-01)
- [ ] Django admin restricted to minimal operators; financial admin policies
- [ ] Centre membership operationally reviewed
- [ ] No shared privileged accounts

## F. Dependencies / headers

- [ ] pip-audit / Dependabot (or equivalent) clean or risk-accepted
- [ ] CSP / CDN vendoring decision executed
- [ ] Security headers verified on live responses

## G. Database

- [ ] PostgreSQL concurrency suite passed
- [ ] Least-privilege DB role
- [ ] TLS to database
- [ ] Backup/restore drill documented

## H. Privacy / ops

- [ ] Logging redaction reviewed
- [ ] Incident response contact path
- [ ] Legal/privacy review for student data handling
