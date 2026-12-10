# P022-BA Consolidated UAT Report

**Date:** 10 December 2026  
**Branch:** `feature_1`  
**B5 acceptance commit:** `338a90d9bccc10632efa1196e58b4c44c1f26cbd`  
**Schema:** `finance.0023` / `accounts.0002`  
**Human business acceptance:** PENDING REVIEW  
**Production:** NOT AUTHORIZED  

## Baseline

Accepted B5 baseline was verified at HEAD `338a90d9bccc10632efa1196e58b4c44c1f26cbd`, parent `07a83ac24bb2e77bc01849aea15824b3dd548818`, branch `feature_1`, ahead 5, behind 0. The implementation commit `07a83ac24bb2e77bc01849aea15824b3dd548818` has parent `782316660d5f3451c45b43917cdb0334118fb2fa`. Working tree contained only unrelated P021-BA PNG modifications, which were preserved.

## Phase acceptance

| Phase | Scope | Technical result | Defects | Reconciliation | Browser | Regression | Acceptance commit | Human review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P022-A | Planning and isolated environment | Environment smoke 30/30; suite 1101 | None recorded | Not applicable | 49/49, overflow 0, console 0 | 1101 passed | `74223e4ec904b95ebe2605587ebc2c3f89572db6` | Pending |
| P022-B1/B1A | Institute operations | 165 technical PASS | None opened | Operational KPI reconciliation PASS | 140/140 | 1110 passed | `0609c90e938d28862e5de53dd01283c08b598609` | Pending |
| P022-B2/B2A | Student finance | 165 technical PASS | None opened | Sampled variance 0.00 | 147/147 | 1119 passed | `d15408951977dceac18fb40952c3c6176e6acb5f`; B2A evidence `100be4b1500a84b49718ddefc77356f2f1371f14` | Pending |
| P022-B3/B3A | Expenses and faculty compensation | 120 technical PASS; 41 overlays non-additive | None opened; browser GET 405 was a script correction | Variance 0.00; EX20 preserved | 182/182 | 1126 passed | `b818d85a8ab4186e9aecae29840de9561919a3ce` | Pending |
| P022-B4/B4A | Unified financial reporting | 50 technical PASS | None; harness corrections only | Variance 0.00; EX20 and Centre scope preserved | 21/21 representative | 1128 passed | `782316660d5f3451c45b43917cdb0334118fb2fa` | Pending |
| P022-B5/B5A | Usability, security and operations | AUTH 25 and UX 20 technical PASS | B5-D01 corrected and closed | B4 evidence remained valid | 27/27 representative | Focused 31 passed; B4 full suite reused | `338a90d9bccc10632efa1196e58b4c44c1f26cbd` | Pending |

Accepted phases were not rerun as complete suites. Full regression was executed once for consolidated acceptance.

## Catalogue reconciliation

Authoritative unique catalogue count is **565**.

| Status | Count |
| --- | ---: |
| PASS | 565 |
| RETEST PASS | 0 |
| FAIL | 0 |
| BLOCKED | 0 |
| NOT EXECUTED | 0 |
| NOT APPLICABLE | 0 |

BA executed the remaining 24 CENTRE identities and 13 numbered E2E identities that previously lacked identity-level records. Those 37 rows are TECHNICAL PASS in `docs/verification/p022-ba/scenario-results.json`. Letter overlays and `UAT-DAY-*` remain non-additive. Human review remains pending for every identity.

Reused evidence: B1–B5 phase matrices and scenario JSON, plus B5 browser evidence for the KPI correction.

## Requirements traceability

| Classification | Status |
| --- | --- |
| Implemented and technically verified | In-scope authentication, operations, student finance, expenses, faculty compensation, unified reporting, Centre authorization, private files, and responsive usability |
| Implemented with optional verification deferred | Seven-width coverage after B3, ORM 500/1000 after B3, PostgreSQL performance, complete WCAG certification |
| Approved deferred functionality | MFA, SSO, student Centre backfill, historical as-of reporting, UF-DIFF-RP, financial exports, faculty payout proof uploads, automatic reminders |
| Blocked by infrastructure | PostgreSQL concurrency, durable private storage, deployed HTTPS/HSTS, log shipping, backup/restore, operational MOT cutover |
| Pending human business acceptance | All technically accepted in-scope requirements |
| Out of Release 1 scope | General ledger, profit and loss, payroll, payment gateway, certificates |

Deferred features are not classified as implemented. Technical acceptance is not human business acceptance. No mandatory in-scope requirement was left without valid evidence.

## Financial integrity

Accepted B2, B3 and B4 reconciliation evidence remains valid. Recorded variance is 0.00. EX20 separation and Centre scope compatibility remain preserved. BA did not change financial calculations. Focused BA journeys posted synthetic payments, issued a synthetic receipt under test override, created a fee follow-up, and reversed expense and faculty payments without changing approved calculation rules.

## Security

Accepted P021 and P022-B5 evidence remains valid for authentication, password policy, throttling, session security, role and object authorization, Centre isolation, CSRF, POST-only mutations, private attachments, receipt confidentiality, safe errors, and financial history protection. Smoke verification rejected counsellor access to the expense list with 403. Infrastructure security is not claimed from application configuration alone.

## Defects

| ID | Module | Severity | Root cause | Correction | Retest | Status | Remaining risk |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B5-D01 | Responsive usability | S3 | KPI currency values wrapped on narrow cards | `07a83ac24bb2e77bc01849aea15824b3dd548818` | B5 browser recheck and BA smoke | VERIFIED CLOSED | Low; amounts remain on one line |
| B3 browser GET | Expense reversal verification | Script defect | Verification requested a POST-only endpoint with GET | Script used the detail confirmation surface | B3 browser rerun | Closed as non-product | None for product behaviour |
| H-B4-01 to H-B4-06 | B4 harness | Script defect | Fixture and assertion setup | Harness corrections | B4 acceptance | Closed as non-product | None for product behaviour |

No unresolved mandatory S1 or S2 defects remain. No S3 or S4 defect awaits business waiver.

## Deferred verification

| Item | Reason | Alternative evidence | Remaining risk | Required before production | Next action |
| --- | --- | --- | --- | --- | --- |
| Full seven-width matrix after B3 | Risk-based policy | B1–B3 seven-width packs; B4/B5/BA representative widths | Low layout regression on untested widths | No, unless a layout defect appears | Repeat only if UI changes |
| ORM populations of 500 and 1000 after B3 | Risk-based policy | B3 bounded results; later checks at 10 and 100 | Query growth on larger SQLite sets | No for application acceptance; PostgreSQL remains PB-01 | Verify on isolated PostgreSQL during P023 |
| Extended accessibility | Complete WCAG certification was not in scope | Label checks and representative screens | Unmeasured contrast and screen-reader gaps | Human review should note limitations | Business review records observations |
| Live HTTPS, storage, backup and PostgreSQL | Infrastructure not provisioned | Application configuration and SQLite evidence | Production behaviour unverified | Yes | P023 infrastructure verification |

## Smoke and KPI verification

Compact smoke against isolated UAT covered startup, authorized login, dashboard, enquiry, admission, payment, fee dues, expenses, faculty compensation, finance reports, counsellor expense rejection, and logout at 375px and 1440px. All required pages returned 200. Overflow was absent. KPI values used `nowrap` and were not clipped. ₹58,500.00 and ₹18,500.00 remained on one line.

## Regression and migration

Full regression under `config.settings.test`: 1133 collected, exit code 0. No skip markers are defined in the suite, so a successful exit records the collected set as passed. Focused regression collected 33, exit code 0. Isolated test database was in-memory SQLite. System check reported no issues. `makemigrations --check --dry-run` reported no changes. Graph ends at `finance.0023` / `accounts.0002`.

## Receipt and fee schedule status

Operational receipt issuance remains disabled. External MOT register verification remains pending. Synthetic issuance stays disabled by default in base settings. Operational fee schedule activation remains fail-closed. Cutover checklist for later authorized execution:

1. Confirm Director authorization for operational receipt cutover.
2. Verify the external MOT register and next MOT number.
3. Confirm receipt VOID integration readiness.
4. Confirm sequence continuity before enabling issuance.
5. Confirm operational fee schedule activation authorization separately.
6. Do not enable either control from this technical consolidation.
