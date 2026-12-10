# P021 Consolidated Security Findings Register

**Date:** 7 December 2026 · **Phase:** P021-BA  
Supersedes phase-local status narrative; does not silently drop findings.

| ID | Severity | Classification | Remediation | Verification | Residual / next action | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| F-AUTHZ-01 | High | Application remediation verified | B2 | B2/BA | None | Eng |
| F-ADM-01 | High | Application remediation verified | B2 | B2 | Broader DB integrity → F-FIN-01 | Eng |
| F-FIN-01 | High | Residual risk requiring mitigation | B4 partial | B4/BA | Ops: restrict privileged DB; no QuerySet.update on financials | Director/DBA |
| F-AUTH-01 | Medium | Application remediation verified | B1 | B1 | MFA deferred | Eng |
| F-SESS-01 | Medium | Application remediation verified | B1 | B1 | Secure cookies deploy-dependent | Eng/Ops |
| F-AUD-01 | Medium | Residual / deferred | B6 design only | docs | Central audit app still stub | Eng (later) |
| F-FILE-01 | High (prod) | App remediated; infra pending | B5 | B5/BA | Provision durable private storage | Ops |
| F-FILE-02 | Low | Application remediation verified | B5 | B5/BA | None | Eng |
| F-HDR-01 | Medium | Partially remediated | B6 CSP-RO | B6 | CDN/inline; enforcement deferred | Eng |
| F-HDR-02 | Low | App remediated; infra pending | B6 HSTS config | B6/BA | Deployed HTTPS/HSTS verify | Ops |
| F-ENQ-01 | Medium | Deferred with justification | backlog | — | Enquiry Max+1 concurrency | Eng (post-R1 if approved) |
| F-DEP-01 | Medium | Residual process | B6 point-in-time clean | B6 | Continuous CVE monitoring | Ops/Eng |
| F-PG-01 | High (prod) | Unresolved production blocker | design+SQLite tests | B4/BA | Isolated PostgreSQL verification plan | Ops/Eng |
| F-OBJ-01 | Medium | Application remediation verified | B2/B3 | B3/BA | FI17 student Centre object slice N/A | Eng |
| F-LOG-01 | Low | App remediated; infra pending | B6 | B6/BA (redaction) | Log shipping/monitoring | Ops |
| F-AUTHZ-02 | Low | Application remediation verified | B3 | B3/BA | None | Eng |
| F-FIN-02 | Informational | Application remediation verified | B4 | B4/BA | Cutover still gated | Eng |

Suspected S-1..S-3 remain informational (email backend, ALLOWED_HOSTS ops, future metric envelopes).
