# P021 Consolidated Security Requirements Traceability Matrix

**Phase:** P021-BA · **Date:** 7 December 2026  
**Authority:** Repository specs + accepted B1–B6 evidence. Identifiers not invented.

## Status legend

VERIFIED · PARTIALLY VERIFIED · BLOCKED · DEFERRED · NOT APPLICABLE

## SR01–SR40 (architecture)

| ID | Domain | Implementation | Tests / evidence | Status | Residual / prod dependency |
| --- | --- | --- | --- | --- | --- |
| SR01 | AuthN | Django auth + login_required | B1 + BA AUTH-* | VERIFIED | — |
| SR02 | AuthZ | common.permissions helpers | B2/B3 + BA | VERIFIED | — |
| SR03 | Deny default | role helpers | B2 | VERIFIED | — |
| SR04 | Least privilege | role matrices | B2 | VERIFIED | — |
| SR05 | Labels ≠ perms | helpers | B2 | VERIFIED | — |
| SR06 | is_staff ≠ business | admin + helpers | B2 | VERIFIED | — |
| SR07 | Object authZ | scoped QS | B2/B3 + BA | VERIFIED | FI17 student Centre slice N/A |
| SR08 | Centre scope | membership services | B3 + BA | VERIFIED | FI17 |
| SR09 | Revocation next request | membership revoke | B3 + BA CTR-* | VERIFIED | — |
| SR10 | No leakage | envelopes + 404 | B3 | VERIFIED | — |
| SR11 | Financial services | finance services | B4 + BA FIN-* | PARTIALLY VERIFIED | F-FIN-01 DB residual |
| SR12 | Atomicity | atomic + select_for_update | B4 | PARTIALLY VERIFIED | F-PG-01 |
| SR13 | Uniqueness/concurrency | constraints + locks | B4 | BLOCKED | F-PG-01 PG verify |
| SR14 | Self-approval | expense/FC rules | B4 | VERIFIED | — |
| SR15 | Reversal auth+reason | reverse_* services | B4 + BA | VERIFIED | — |
| SR16 | History preserved | no hard delete | B4 + BA | VERIFIED | — |
| SR17 | Receipt immutability/VOID | receipt services | B5 + BA | VERIFIED | cutover PENDING |
| SR18 | GET non-mutating | reports/dashboard | P020/B6 | VERIFIED | — |
| SR19 | CSRF | middleware | B6 + BA | VERIFIED | — |
| SR20 | Safe render | autoescape | B6 + BA XSS | VERIFIED | — |
| SR21 | SQLi resistance | ORM | B6 | VERIFIED | — |
| SR22 | Private file authZ | confidential_delivery | B5 + BA | PARTIALLY VERIFIED | F-FILE-01 prod |
| SR23 | Upload limits | validate_attachment_upload | B5 | VERIFIED | — |
| SR24 | Log minimization | security_logging | B6 + BA LOG-* | PARTIALLY VERIFIED | shipping PENDING |
| SR25 | Secrets out of VCS | .gitignore / env | B6 | VERIFIED | ops rotation out of scope |
| SR26 | Prod fail-safe | production.py | B6 | PARTIALLY VERIFIED | deploy verify PENDING |
| SR27 | Session/auth policy | B1 middleware | B1 | VERIFIED | MFA deferred |
| SR28 | Dependency review | pip_audit B6 | B6 | PARTIALLY VERIFIED | F-DEP-01 continuous |
| SR29 | Safe errors | DEBUG False prod | B6 + BA | PARTIALLY VERIFIED | deploy PENDING |
| SR30 | Reporting read-only | unified reports | P020 | VERIFIED | — |
| SR31 | Scope compatibility | FI17 rules | P020/B3 | VERIFIED | — |
| SR32 | Zero ≠ restricted | envelopes | P020 | VERIFIED | — |
| SR33 | Preserve business rules | BA no feature change | BA | VERIFIED | — |
| SR34 | Isolated synthetic tests | pytest test settings | BA | VERIFIED | — |
| SR35 | PG concurrency documented | B4 plan | B4/BA | BLOCKED | F-PG-01 |
| SR36 | No frontend-only auth | server checks | B2 | VERIFIED | — |
| SR37 | Audit evidence | domain histories | B4/B6 | PARTIALLY VERIFIED | F-AUD-01 stub |
| SR38 | Prod activation unauthorized | gates False | BA CK-issuance | VERIFIED | — |
| SR39–SR40 | Residual architecture items | specs | P021-A | VERIFIED / DEFERRED | see architecture spec |

## FS01–FS48 (private files / receipts)

| Range | Status | Evidence | Residual |
| --- | --- | --- | --- |
| FS01–FS39 | VERIFIED (app) | P021-B5 + BA FILE/RCP/PDF | — |
| FS40–FS42 | PARTIALLY VERIFIED / BLOCKED | prod storage readiness docs | F-FILE-01 |
| FS43–FS48 | VERIFIED | B5 acceptance gates | — |

## AP01–AP56 (application / production)

| Range | Status | Evidence | Residual |
| --- | --- | --- | --- |
| AP01–AP31 | VERIFIED (app) | P021-B6 + BA | deployed HTTPS PENDING |
| AP32–AP42 | PARTIALLY VERIFIED | logging/redaction | shipping/monitoring PENDING |
| AP43–AP50 | PARTIALLY VERIFIED | dependency/backup docs | ops verification PENDING |
| AP51–AP56 | VERIFIED | preserve B1–B5 + gates | production NOT AUTHORIZED |
