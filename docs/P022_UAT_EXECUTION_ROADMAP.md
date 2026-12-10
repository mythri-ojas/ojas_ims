# P022 UAT Execution Roadmap

**Phase:** P022-A planning view of B1→BA  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Scope](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md) · [Environment](P022_UAT_ENVIRONMENT_SETUP_GUIDE.md)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Roadmap overview

```text
P021-BA (C111) ──► P022-A (plan/env) ──► B1 ops ──► B2 student finance
                                      ──► B3 expense/faculty ──► B4 reporting
                                      ──► B5 UX/security ──► BA sign-off
```

P022-A does **not** start B1 execution. C112 is reserved for P022-A acceptance after the planning/evidence pack.

---

## 2. Phase detail

### P022-A — Planning & isolated environment (current)

| Item | Status |
| --- | --- |
| Docs (9) + verification index | This pack |
| `config.settings.uat` + safety + seed commands | Present in working tree |
| Environment smoke | Placeholders only |
| Business scenarios | **NOT EXECUTED** |
| Decision IDs | D-P022-01…04 reserved; C112 pending |
| Exit | Planning gates + smoke evidence; not business sign-off |

### P022-B1 — Operations — **TECHNICAL ACCEPTED (C113 / D-P022-05)**

| Prefixes | Focus |
| --- | --- |
| UAT-AUTH, UAT-DASH, UAT-ENQ, UAT-COURSE, UAT-FAC, UAT-BATCH, **UAT-ADM** | Auth, ops dashboard, enquiry, masters, batches, admissions (incl. initial-payment boundary) |

**Entry:** P022-A accepted (C112). Fresh seed.  
**Exit (met):** No open Critical/High in B1 scope; evidence pack `docs/verification/p022-b1/`; suite **1110**; browser **140/140**. Human business sign-off **PENDING**.  
**Actual B1 volume:** AUTH 25 + DASH 20 + ENQ 30 + COURSE 15 + FAC 20 + BATCH 25 + ADM 30 = **165**. CENTRE deep coverage remains B5-owned; ADM authorized in B1 (not deferred to B2).

### P022-B2 — Student finance — **TECHNICAL ACCEPTED (C114 / D-P022-06)**

| Prefixes | Focus |
| --- | --- |
| UAT-PAY, UAT-RCT, UAT-DUES, UAT-FUP (+ finance E2E overlays) | Pay → fee-change → reverse → synthetic receipt → FIFO/dues → follow-up |

**Entry:** P022-B1 accepted (C113).  
**Exit (met):** B2 **165 PASS**; recon sample variance **0.00**; browser **147/147**; evidence `docs/verification/p022-b2/`. Human sign-off **PENDING**.  
**Constraints preserved:** operational MOT issuance false; public schedule activation fail-closed; synthetic activation/issuance test-only.

### P022-B3 — Expense & faculty compensation — **TECHNICAL ACCEPTED (C115 / D-P022-07)**

| Prefixes | Focus |
| --- | --- |
| UAT-EXP, UAT-REC, UAT-FCOMP | Draft→approve→pay→reverse; recurring generate; entitlement→payout→reverse |

**Actual B3 volume:** 50 + 25 + 45 = **120** technical PASS. Letter overlays are non-additive. Human sign-off **PENDING**. Evidence: `docs/verification/p022-b3/`.

### P022-B4 — Reporting / unified finance

| Prefixes | Focus |
| --- | --- |
| UAT-UFIN, UAT-DASH (UF tiles), remaining UAT-E2E finance | Activity/balance/reports/drill-downs; exclude UF-DIFF-RP |

**Planned volume:** UFIN 50 + remaining DASH/E2E finance ≈ **~60–70**.

### P022-B5 — Usability & security negatives

| Prefixes | Focus |
| --- | --- |
| UAT-UX, remaining UAT-CENTRE, UAT-AUTH negatives | Responsive UX; CSRF; unauthorized URLs; denied downloads |

**Planned volume:** UX 20 + remaining CENTRE/AUTH negatives ≈ **~40–50**.

### P022-BA — Consolidated sign-off

| Activity | Status target |
| --- | --- |
| Reconcile all 565 scenario outcomes | Complete sheet |
| Financial reconciliation sample | Per spec |
| Defect disposition | Zero Critical/High open |
| Business sign-off template | Signed → clears PB-09 |
| Production | **Still NOT AUTHORIZED** without PB-10 + infra |

---

## 3. Dependency & blocker gates

| Gate | Blocks |
| --- | --- |
| Isolation smoke fail | All execution |
| Open Critical money/security defect | Current phase exit |
| PB-08 live MOT | Operational receipt scenarios (synthetic path still allowed) |
| PB-01…PB-07, PB-11 | Go-live, not isolated UAT entry |
| PB-09 | Production readiness claim |
| PB-10 | Any deploy |

---

## 4. Suggested calendar posture (non-binding)

| Wave | Relative order | Notes |
| --- | --- | --- |
| A | 1 | Docs + env only |
| B1 | 2 | Unblocks masters/enquiry |
| B2 | 3 | Needs B1 users/centres fluency |
| B3 | 4 | Can partially parallelize after B1 if staffing allows |
| B4 | 5 | Prefer after B2/B3 data exists |
| B5 | 6 | Continuous negatives OK earlier; formal close late |
| BA | 7 | After all waves + reconciliation |

Exact dates are owned by the Business UAT Lead; this roadmap does not invent a calendar.

---

## 5. Evidence pack naming

| Phase | Path |
| --- | --- |
| A | `docs/verification/p022-a/` |
| B1…B5 | `docs/verification/p022-b1/` … `p022-b5/` (create when executing) |
| BA | `docs/verification/p022-ba/` (create when executing) |

---

## 6. Hard statements

**P022-B1/B1A TECHNICAL EXECUTION ACCEPTED (C113).**  
**P022-B2/B2A TECHNICAL EXECUTION ACCEPTED (C114).**  
**P022-B3/B3A TECHNICAL EXECUTION ACCEPTED (C115).**  
**FORMAL HUMAN BUSINESS UAT SIGN-OFF PENDING.**  
**P022-B4…B5 / BA NOT STARTED.**  
**PRODUCTION NOT AUTHORIZED.**
