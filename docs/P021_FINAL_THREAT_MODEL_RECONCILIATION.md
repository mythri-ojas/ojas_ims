# P021 Final Threat Model Reconciliation

**Date:** 7 December 2026

| Threat theme | STRIDE | Controls | Status |
| --- | --- | --- | --- |
| Identity spoofing | S | Auth + session rotation/idle/absolute | Controlled (B1) |
| Credential attacks | S | Password validators + LoginThrottle | Controlled; MFA deferred |
| Session hijacking | S | HttpOnly/SameSite; Secure in prod | App OK; deploy verify PENDING |
| Privilege escalation | T | role_required helpers; admin narrowed | Controlled (B2) |
| Unauthorized object access | T | scoped QS / 404 | Controlled (B2/B3) |
| Cross-Centre access | T | membership + revoke | Controlled (B3) |
| Financial tampering | T | services + immutability | App controlled; F-FIN-01 residual |
| Duplicate financial ops | T | idempotency + locks | Design OK; F-PG-01 OPEN |
| Receipt manipulation | T | gates + VOID + snapshots | Controlled; cutover PENDING |
| Unauthorized approvals/reversals | T | role + reason rules | Controlled (B4) |
| Information disclosure | I | envelopes, no-store, redaction | Controlled; log shipping PENDING |
| Private document exposure | I | private storage + authZ | App OK; durable storage PENDING |
| Injection | T | ORM + autoescape + CSRF | Controlled (B6) |
| Resource exhaustion | D | upload limits + throttle | Partial; no WAF claimed |
| Operational failures | D | health endpoints + incident docs | Planning; ops verify PENDING |

ASVS-aligned coverage exists for authN/Z, session, CSRF, output encoding, and file controls at development level. **No formal ASVS certification.**
