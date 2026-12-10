# P019-B2 — Faculty Compensation Entitlement Drafting

**Task:** OjasIMS-R1-P019-B2 / B2A  
**Result:** **ACCEPTED**  
**Decisions:** **C71** (implementation), **C72** (acceptance)

---

## Checkpoint

| Item | Actual |
| --- | --- |
| Parent | P019-B1A `a3f5ed4` |
| Schema | `finance.0020_faculty_compensation_entitlement_foundation` |
| Baseline suite (B1A) | **874** |
| Current suite | **888 passed** |
| Delta | **+14** |
| Browser | 10 × 7 = **70**, overflow **0**, console **0** |

## Gates

| Gate | Result |
| --- | --- |
| C68–C70 preserved | PASS |
| FIXED obligation = fixed_amount | PASS |
| PERCENT base = POSTED + `batch_at_payment` in scope | PASS |
| NULL attribution / REVERSED excluded | PASS |
| FCE allocated on submit | PASS |
| Draft / submit / withdraw | PASS |
| Centre scope | PASS |
| Financial separation (EX20) | PASS |
| Matrix ≥160 | PASS |
| E2E draft→submit→withdraw | PASS |
| Migration additive `0020` | PASS |
| Django check / no drift | PASS |
| No approval / payout (B3/B4) | PASS |

## B3 readiness

Entitlement drafts and pending submissions are ready. Do not start approval until authorized.

## Stop

**P019-B3 not started.** Not pushed.
