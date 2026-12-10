# P021-B6 — Application Security Specification

**Decisions:** C109 / C110  
**Baseline:** P021-B5A `8d54427…`  
**Schema:** unchanged (`finance.0023`)

## Requirements (AP01–AP56)

Adopted where compatible with B1–B5 controls and Render proxy architecture.

| Group | Status |
| --- | --- |
| AP01–AP16 DEBUG/secret/host/HTTPS/cookies/CSRF/GET safety | Verified (app config) |
| AP17–AP22 Headers / CSP-RO / assets | Verified; CSP enforcement deferred (CDN/inline) |
| AP23–AP28 XSS/SQL/redirect/validation/size | Verified / ORM parameterized |
| AP29–AP31 Confidential delivery + error disclosure | Verified |
| AP32–AP42 Logging / redaction / correlation | Verified (shipping PENDING) |
| AP43–AP50 Dependencies / secrets / health / backup docs | Assessed / documented |
| AP51–AP56 Production gates / preserve B1–B5 | Verified |

## Key remediations

- Production HSTS (`SECURE_HSTS_SECONDS=300`, no subdomains/preload).
- Explicit project `LOGGING` + `ojasims.*` loggers + redaction filter.
- Request correlation + Permissions-Policy middleware.
- Safe error handlers + CSRF failure view.
- `/health/live/` liveness endpoint.
- Production fail-closed guards for secret/hosts/CSRF origins.
