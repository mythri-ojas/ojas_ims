# P022-B5 Usability, Security and Operational UAT Report

**Date:** 10 December 2026  
**Branch:** `feature_1`  
**B4 acceptance commit:** `782316660d5f3451c45b43917cdb0334118fb2fa`  
**Schema:** `finance.0023` / `accounts.0002`  
**Human business UAT:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED  

## Baseline

Accepted B4 baseline was verified at HEAD `782316660d5f3451c45b43917cdb0334118fb2fa`, parent `b818d85a8ab4186e9aecae29840de9561919a3ce`, branch `feature_1`, ahead 3, behind 0. Accepted B4 full regression was 1128 passed under `config.settings.test`. Working tree contained only unrelated P021-BA PNG modifications, which were preserved. Previous UAT suites were not rerun merely to establish the baseline.

## Isolated environment

`config.settings.uat` used disposable `.uat/uat_db.sqlite3` and `.uat/media`. Environment marker was `OJASIMS_ISOLATED_UAT`. Email backend was locmem. Operational receipt issuance remained disabled. Synthetic users and records were seeded. Neon was not accessed. `.env` was not modified.

Automated security and workflow checks ran under `config.settings.test` with in-memory SQLite.

## Coverage

| Group | Result |
| --- | --- |
| UAT-AUTH-001 through 025 | TECHNICAL PASS |
| UAT-UX-001 through 020 | TECHNICAL PASS |
| Representative UAT-CENTRE cases 001, 009, 017, 025, 026, 027 | TECHNICAL PASS |
| Applicable reused E2E identities | TECHNICAL PASS from prior B1–B4 evidence |
| Integrated security workflows A–L | TECHNICAL PASS |
| Daily operational workflow | TECHNICAL PASS |

Scenario identities were not double-counted. Human review remains pending for every recorded row.

## Authentication and session

Valid login, invalid credentials, inactive-user rejection, generic failure messages, 15-character password policy, five-failure throttling, safe redirect handling, POST-only logout, CSRF protection, idle timeout of 30 minutes, absolute lifetime of 12 hours, password-change invalidation of other sessions, and inactive-user session revocation were verified. Production cookie configuration was reviewed in `config/settings/production.py`. Live HTTPS and reverse-proxy behaviour were not claimed. MFA and SSO were not introduced.

## Roles, Centre scope and object access

Director, Admin, Manager, Counsellor, Finance, Receptionist and Coordinator were checked against dashboard, enquiry, admission, course, faculty, batch, fee dues, expense, report and faculty compensation screens. Server-side denials were checked in addition to page status. Counsellor `is_staff` did not grant expense or payment collection access.

Single-Centre scope, multi-Centre scope, authorized Centre switching, forged Centre selection, revoked membership, inactive Centre exclusion, empty membership scope, forged object identifiers and unauthorized direct URLs were verified. Centre-selected student metrics remained unavailable rather than exposing organization-wide student amounts.

## Financial mutation and private files

Unauthorized payment creation, unauthorized reversal, manager self-approval, manager expense payment, overpayment and GET approval were rejected. Director GET of the reversal confirmation page did not change payment status. Receipt detail, print and PDF GET requests did not advance receipt sequence numbers. Operational MOT issuance remained disabled.

Authorized attachment download returned private cache headers and `nosniff`. Unauthorized and cross-Centre downloads were denied. Unsupported file type was rejected. Private media was not publicly served. Malware scanning and durable production storage were not claimed.

## Error handling

Invalid enquiry submission did not create a blank enquiry. Missing receipts and missing pages returned safe 404 responses. Controlled 500 handling did not expose a traceback. The health endpoint returned `{"status": "ok"}` without credentials.

## Responsive usability, navigation and accessibility

Representative browser coverage executed 27 screen-width combinations: login, dashboard, enquiry register, admission detail, payment form, fee dues register, expense detail, faculty compensation workspace and finance reports at 375px, 768px and 1440px. All returned 200. Overflow 0. Console errors 0. Failed requests 0. Mobile sidebar opened and closed. Official logo was present. Anantapuramu branding was present on the authenticated shell.

Form labels were present on the exercised screens. Keyboard and screen-reader certification was not performed. Complete WCAG certification is not claimed. Status badges observed in screenshots include text as well as colour.

## Daily operational workflow

The synthetic workflow covered counsellor login, enquiry creation, follow-up, course and batch selection, manager conversion, initial payment by Admin, subsequent collection by Finance, outstanding balance verification, fee dues and follow-up access, expense creation, independent Director approval, Finance expense payment, Admin entitlement approval, Finance faculty payout, Director dashboard and report access, and POST logout. Self-approval was rejected. Operational receipt issuance was not activated.

## Operational readiness

| Area | Application-level status | Infrastructure status |
| --- | --- | --- |
| Startup and settings modules | Present | Deployment not executed |
| Migration instructions | `migrate` documented; graph ends at `finance.0023` / `accounts.0002` | Production migration not executed |
| Environment configuration | `.env.example` and production settings exist | Secrets were not inspected or changed |
| Static assets | `build.sh` runs `collectstatic`; WhiteNoise configured | Production collection not executed |
| Health endpoint | `/health/live/` returns liveness only | Deployed probe not executed |
| Error logging | Application logging exists | Log shipping remains PB-05 |
| Private storage | Local private media and authorized download | Durable storage remains PB-02 |
| Backup and restore | Plan exists in `docs/P021_B6_BACKUP_AND_RECOVERY_PLAN.md` | Restore drills remain PB-06 and PB-07 |
| Deployment documentation | README, `render.yaml`, production settings | Deploy not authorized |
| Receipt cutover | Operational issuance disabled | PB-08 remains open |
| User, role and Centre administration | Implemented application flows | Human onboarding review pending |

Application-level readiness is distinct from infrastructure readiness, human business acceptance and deployment authorization.

## Production blockers

PB-01 through PB-11 remain OPEN. F-PG-01 remains OPEN. SQLite and configuration review do not resolve infrastructure blockers.

## Defect

B5-D01: KPI currency amounts wrapped the final digits on narrow cards. Corrected in `static/css/typography.css` so amounts remain on one line. Reverified in the browser.

## Human review instructions

Business reviewers should sign in with synthetic UAT users only, confirm role-specific actions, Centre switching, the daily enquiry-to-report workflow, receipt and attachment access, and responsive screens at phone, tablet and desktop widths. Record acceptance on `docs/P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md`. Technical PASS is not business sign-off.

## Deferred verification

Seven-width coverage beyond 375, 768 and 1440 was not repeated. 320px was not required after the layout correction and is not marked PASS. ORM populations of 500 and 1000 were not executed. PostgreSQL performance is not claimed. Full regression was not repeated because the only product change was presentation CSS and the accepted B4 result of 1128 passed remains the latest full-suite evidence. The new B5 harness passed in focused execution.
