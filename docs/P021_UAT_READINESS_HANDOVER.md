# P021 → P022 UAT Readiness Handover

**Date:** 7 December 2026

## Entry criteria
- [x] Accepted development baseline through P021-BA
- [x] Module inventory complete for R1 in-scope apps
- [x] Known limitations / blockers documented
- [x] Synthetic UAT data approach defined (isolated; no operational seed)
- [x] Role-based access matrix available
- [x] Financial reconciliation scenarios listed
- [x] Receipt test-mode safety (issuance False)
- [x] Centre isolation requirements documented
- [ ] Business UAT execution (P022 — not started)
- [ ] UAT sign-off

## Recommended UAT outline
1. Auth/session/password change
2. Role matrix smoke per module
3. Centre membership + revoke
4. Enquiry → admission → payments → receipt reprint (synthetic gates only)
5. Fee dues / schedule / follow-up happy paths
6. Expense draft → approve → pay → reverse
7. Recurring generate (no auto-pay)
8. Faculty entitlement → payout → reverse
9. Unified finance totals comprehension (not P&L)
10. Negative tests: unauthorized URLs, CSRF, denied downloads

## Decision
**READY FOR P022 ISOLATED USER ACCEPTANCE TESTING** (entry).  
Business acceptance **not** approved. Production **not** authorized.

## P022-A update (8 December 2026 / C112)

P022-A completed planning, RTM, scenario catalogue, isolated `config.settings.uat` environment, synthetic fixtures, defect/sign-off processes, environment smoke **30/30**, browser smoke **49/49**, regression **1101**. Evidence: `docs/verification/p022-a/`, `docs/P022_*.md`.

- [x] Isolated UAT environment prepared
- [x] Synthetic fixture procedure prepared
- [ ] Business UAT execution (starts P022-B1 — not started)
- [ ] UAT sign-off

**READY FOR P022-B1 — INSTITUTE OPERATIONS UAT** (pending separate authorization).
