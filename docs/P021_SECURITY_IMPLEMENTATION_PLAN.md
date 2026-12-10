# P021 Security Implementation Plan (roadmap — P021-A)

**P021-A status:** Audit/architecture acceptance (this document).  
**Do not start B1 in this phase.**

## Phase map

| Phase | Scope | Primary findings | Migrations? |
| --- | --- | --- | --- |
| **P021-A** | Architecture, STRIDE, inventories, findings, roadmap | — | None |
| **P021-B1** | Authentication, passwords, sessions, login hardening | F-AUTH-01, F-SESS-01 | **DONE** — `accounts.0002` LoginThrottle |
| **P021-B2** | Role / object / admin / dashboard authorization | F-AUTHZ-01, F-ADM-01, F-OBJ-01 (partial) | **DONE** — no migration |
| **P021-B3** | Centre isolation + reporting leakage hardening | F-AUTHZ-02, F-OBJ-01 (Centre) | **DONE** — no migration |
| **P021-B4** | Financial integrity, approvals, reversals, concurrency, bypass hardening | F-FIN-01 (partial), F-FIN-02, F-PG-01 (open) | **DONE** additive `finance.0023`; F-PG-01 remains OPEN |
| **P021-B5** | Private files / receipt delivery | F-FILE-02, F-FILE-01 (app) | **DONE** app; prod storage PENDING |
| **P021-B6** | Application / production / logging / HSTS | F-HDR-02, F-LOG-01, F-HDR-01 partial | **DONE** app; deploy/shipping PENDING |
| **P021-BA** | Consolidated acceptance + traceability | all reconciled | **DONE (C111)**; infra blockers OPEN; P022 next |
| **P021-B5** | Private files, receipts, sensitive data, cache headers | F-FILE-02 DONE; F-FILE-01 app DONE / prod PENDING; F-LOG-01 residual → B6 | **DONE** — no migration; durable storage ops PENDING |
| **P021-B6** | AppSec headers, CSP/CDN, dependencies, prod config, logging | F-HDR-02 DONE (deploy PENDING); F-LOG-01 DONE (shipping PENDING); F-HDR-01 PARTIAL CSP-RO; F-DEP-01 process residual; F-AUD-01 design deferred | **DONE** — no migration |
| **P021-BA** | Consolidated security acceptance | All open must be closed or explicitly accepted | Freeze |

## Cross-cutting rules

- Preserve accepted financial business rules (SR33).  
- No permission expansion without explicit matrix approval.  
- No Neon/.env/deploy in development phases.  
- Deferred finance features remain deferred (SR39).  
- Security acceptance ≠ production authorization (SR40).

## Deliverables per future phase

Each B* phase: focused tests, evidence under `docs/verification/p021-b*/`, decision log entry, local checkpoint when authorized.

## Production blockers (carry-forward)

1. PostgreSQL concurrency verification  
2. Durable private storage  
3. Receipt/MOT cutover gates  
4. Dependency continuous monitoring  
5. Dashboard/admin authorization hardening  
6. Operational backup/restore  
7. Explicit production go-live authorization after P021-BA
