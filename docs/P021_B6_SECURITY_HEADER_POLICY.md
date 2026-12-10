# P021-B6 — Security Header Policy

| Header | Owner | Value / mode |
| --- | --- | --- |
| Strict-Transport-Security | Django SecurityMiddleware (production) | `max-age=300` initially; no includeSubDomains; no preload |
| X-Content-Type-Options | Django / B5 confidential delivery | `nosniff` |
| X-Frame-Options | Django | `DENY` |
| Referrer-Policy | Django production | `same-origin` |
| Permissions-Policy | ApplicationSecurityHeadersMiddleware | camera/mic/geo/payment disabled |
| Content-Security-Policy-Report-Only | production only | `'self'` + jsDelivr; **not enforced** (CDN + inline shell residual / P8) |
| Cache-Control private,no-store | B5 confidential delivery | preserved for receipts/attachments |
| X-Request-ID | RequestCorrelationMiddleware | server-generated (validated inbound optional) |

## HSTS promotion gates

1. 300s — initial verification  
2. 86400s — after stable HTTPS  
3. 2592000s — intermediate  
4. 31536000s — long-term  

includeSubDomains / preload require separate operational approval after all subdomains and eligibility are verified.
