# P021-A — Security Architecture, Threat Model & Baseline Audit

**Decisions:** C97 (SR catalogue + architecture), C98 (P021-A acceptance)  
**Baseline:** P020-BA `b02aad4…` (C96)  
**Schema:** `finance.0022` (unchanged)  
**Remediation:** NOT implemented (audit only)  
**Production:** NOT AUTHORIZED  

## Deliverables

Top-level specs under `docs/P021_*.md` (architecture, threat model, attack surface, roles, data classification, findings, financial integrity, production checklist, implementation plan, testing strategy).

## Evidence index

| File | Content |
| --- | --- |
| `01-baseline-verification.md` | P020 checkpoint |
| `02-authentication-session-review.md` | AuthN/session/password |
| `03-role-object-authorization.md` | RBAC / IDOR |
| `04-centre-isolation.md` | Centre scope |
| `05-financial-integrity.md` | Money services |
| `06-private-files-receipts.md` | Attachments / MOT |
| `07-application-security.md` | CSRF/XSS/SQLi/headers |
| `08-dependency-configuration-review.md` | Deps / settings |
| `09-threat-model-findings.md` | STRIDE ↔ findings |
| `10-regression-and-safety.md` | Suite + safety gates |
| `11-architecture-acceptance.md` | Gate checklist |
