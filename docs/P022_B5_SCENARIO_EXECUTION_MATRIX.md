# P022-B5 Scenario Execution Matrix

Technical status is separate from human business review. Human review remains PENDING HUMAN REVIEW.

| Scenario ID | Requirement | Expected | Actual | Evidence | Technical status | Defect | Human review | Method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UAT-AUTH-001 | C99 | valid login | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-006 | C99 | generic invalid login | generic failure | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-007 | C99 | inactive login denied | not authenticated | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-002 | C99 | password policy enforced | 15 character policy | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-011 | C99 | five failures restrict login | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-012 | C99 | restriction is temporary policy | 900 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-003 | C99 | safe next honoured | /enquiries/ | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-004 | C99 | external next rejected | / | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-005 | C99 | session established after login | True | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-021 | C99 | GET logout rejected | 405 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-022 | C99 | logout without CSRF denied | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-013 | UA19 | CSRF required on logout | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-023 | C99 | POST logout invalidates session | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-016 | C99 | idle timeout logs out | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-017 | C99 | absolute timeout logs out | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-008 | C99 | inactive session revoked | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-018 | C99 | password change invalidates other sessions | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-DAY-01 | UAT-AUTH | auth session smoke | login, throttle, logout, timeout | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-019 | C99 | session clocks configured | 30m idle / 12h absolute | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-020 | C99 | production secure cookie configuration present | SESSION_COOKIE_SECURE | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-024 | C99 | generic failure messaging | correct username and password | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-025 | C99 | CSRF logout protection | 403 without token | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-009 | C99 | wrong password remains generic | generic failure | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-010 | C99 | inactive rejection does not authenticate | not authenticated | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-013 | C99 | throttle limit is 5 | 5 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-014 | C99 | client failure limit configured | 20 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-AUTH-015 | C99 | restriction window configured | 15 minutes | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-A | security workflow A | invalid login and throttling | PASS | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-B | security workflow B | inactive account denial | PASS | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-C | security workflow C | session invalidation | PASS | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-DAY-02 | role matrix | representative role access | {"DIRECTOR": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 200, "reports": 200, "faculty_comp": 200}, "ADMIN": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 200, "reports": 200, "faculty_comp": 200}, "MANAGER": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 200, "reports": 200, "faculty_comp": 200}, "COUNSELLOR": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 403, "reports": 200, "faculty_comp": 403}, "FINANCE": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 200, "reports": 200, "faculty_comp": 200}, "RECEPTIONIST": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 403, "reports": 200, "faculty_comp": 403}, "COORDINATOR": {"dashboard": 200, "enquiries": 200, "admissions": 200, "courses": 200, "faculty": 200, "batches": 200, "dues": 200, "expenses": 403, "reports": 200, "faculty_comp": 403}} | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-017 | SEC | unauthorized expense URL denied | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-D | security workflow D | unauthorized direct URL access | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-018 | SEC | forged object identifier denied | 404 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-E | security workflow E | cross-centre access rejected | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-001 | C52 | default centre membership assigned | 1 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-009 | C52 | multi-centre authorized switch | 302 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-025 | C52 | no active membership has empty scope | empty authorized set | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-026 | C52 | forged centre selection rejected | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-F | security workflow F | revoked membership rejected | membership inactive | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-017 | C52 | revoked membership no longer authorizes centre | access removed | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-CENTRE-027 | C52 | inactive centre excluded from active scope | inactive centre omitted | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-019 | FS* | unauthorized attachment download denied | 404 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-020 | FS* | private media not publicly served | 404 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-G | security workflow G | unauthorized private file download rejected | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-H | security workflow H | unauthorized financial mutation rejected | payment unchanged | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-I | security workflow I | GET does not approve expense | 405 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-014 | UA19 | expense approve GET rejected | 405 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-015 | UA19 | unauthorized collect rejected | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-016 | UA19 | finance cannot reverse payment | 403 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-K | security workflow K | safe error responses | 404 and 500 without traceback | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-J | security workflow J | centre student metric unavailable | UNAVAILABLE | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-007 | UA19 | sidebar navigation present | dashboard rendered | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-008 | UA19 | Anantapuramu branding present | Anantapuramu | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-009 | UA19 | enquiry register readable | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-010 | UA19 | fee dues register readable | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-011 | UA19 | expense workspace readable | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-UX-012 | UA19 | finance reports readable | 200 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-B5-SEC-L | security workflow L | authorized daily operational workflow | ENQ-2026-0001 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-DAY-10 | UAT-UX/AUTH/CENTRE | unauthorized URLs, CSRF, denied downloads | covered by AUTH and UX negatives | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-E2E-001 | C19 | enquiry to admission workflow | ADM-2026-0001 | docs/verification/p022-b5/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | django_testcase_client |
| UAT-E2E-015 | UF* | unified totals after scripted mutations | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-A | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AA | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AB | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AC | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AD | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AE | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AF | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AG | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AH | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AI | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AJ | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AK | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AL | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AM | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AN | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-AN-LIFECYCLE | EF01-EF50 lifecycle | Monthly expenditure lifecycle reconciled | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-B | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-C | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-D | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-E | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-F | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-G | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-H | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-I | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-J | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-K | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-L | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-M | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-N | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-O | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-P | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-Q | IO39 | covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-R | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-S | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-T | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-U | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-V | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-W | IO04 | +5 enq +3 adm +3 new +2 ongoing | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-X | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-Y | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-E2E-Z | SF E2E | overlay covered | Reused unchanged evidence (P022-B1 through B4 E2E) | docs/verification/p022-b1/scenario-results.json | PASS |  | PENDING HUMAN REVIEW | reused_prior_evidence |
| UAT-UX-001 | UA19 | Representative responsive layout | 375px representative screens rendered without overflow | docs/verification/p022-b5/browser-results.json | PASS | B5-D01 | PENDING HUMAN REVIEW | playwright_browser |
| UAT-UX-002 | UA19 | Representative responsive layout | 768px representative screens rendered without overflow | docs/verification/p022-b5/browser-results.json | PASS |  | PENDING HUMAN REVIEW | playwright_browser |
| UAT-UX-003 | UA19 | Representative responsive layout | 1440px representative screens rendered without overflow | docs/verification/p022-b5/browser-results.json | PASS |  | PENDING HUMAN REVIEW | playwright_browser |
| UAT-UX-004 | UA19 | Representative responsive layout | login, dashboard and enquiry register remained readable | docs/verification/p022-b5/browser-results.json | PASS |  | PENDING HUMAN REVIEW | playwright_browser |
| UAT-UX-005 | UA19 | Representative responsive layout | admission detail and payment form remained usable | docs/verification/p022-b5/browser-results.json | PASS |  | PENDING HUMAN REVIEW | playwright_browser |
| UAT-UX-006 | UA19 | Representative responsive layout | fee dues, expense detail, faculty workspace and finance reports remained readable | docs/verification/p022-b5/browser-results.json | PASS | B5-D01 | PENDING HUMAN REVIEW | playwright_browser |

## Deferred verification

- Full seven-width browser matrix was not executed. Representative widths 375, 768 and 1440 were used.
- 320px was not required after the KPI wrapping defect was corrected. This width is not marked PASS.
- ORM populations of 500 and 1000 were not executed.
- PostgreSQL performance verification is not claimed.
- Live HTTPS and reverse-proxy verification is not claimed.
- Complete WCAG certification is not claimed.
- Remaining catalogue CENTRE cases beyond the representative executed set are not marked PASS.
