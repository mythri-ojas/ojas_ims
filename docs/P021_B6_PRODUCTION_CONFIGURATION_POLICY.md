# P021-B6 — Production Configuration Policy

## Mandatory environment variables

| Variable | Rule |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required; ≥40 chars; rejects known test/dev fragments |
| `DJANGO_ALLOWED_HOSTS` | Required; no `*` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Required; `https://` only |
| `DATABASE_URL` | Required |
| `DJANGO_DEBUG` | Must be False |
| `SECURE_HSTS_SECONDS` | Optional override; default **300** |
| Receipt gates | ISSUANCE/EXTERNAL/SYNTHETIC remain fail-closed defaults |

## Trusted proxy

- TLS terminates at Render (or equivalent).
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` assumes sanitized proxy hop.
- Client-supplied proto must not be trusted without that boundary.
- Deployed proxy sanitization remains a **deployment gate**.

## Django deploy check

Synthetic `check --deploy` expected warnings (justified):

- `security.W005` includeSubDomains not True
- `security.W021` preload not True
