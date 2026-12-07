# P021 Residual Security Risk Register

**Date:** 7 December 2026

| Risk ID | Linked finding | Description | Acceptance posture |
| --- | --- | --- | --- |
| R-FIN-DB | F-FIN-01 | Privileged DB/SQL can mutate financial rows bypassing save() | Accepted residual for app; ops mitigation required — **Director must not treat as closed vuln** |
| R-PG | F-PG-01 | Unverified PG concurrency | OPEN blocker |
| R-STORE | F-FILE-01 | Ephemeral/local private storage unsuitable for prod | OPEN blocker |
| R-HSTS | F-HDR-02 | Deployed HTTPS/HSTS unverified | OPEN blocker |
| R-LOG | F-LOG-01 | Production log shipping/alerting unverified | OPEN blocker |
| R-CSP | F-HDR-01 | CSP enforcement deferred (CDN/inline) | Documented partial |
| R-AUD | F-AUD-01 | Central audit stub | Deferred |
| R-DEP | F-DEP-01 | Continuous CVE process | Residual process |
| R-ENQ | F-ENQ-01 | Enquiry code Max+1 races | Deferred backlog |
| R-FONT | — | FreeSans CJK missing glyphs on receipts | Residual presentation |
| R-MFA | F-AUTH-01 | MFA/SSO deferred | Deferred |
