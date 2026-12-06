# P019-B1 — Faculty Compensation Configuration

**Task:** OjasIMS-R1-P019-B1  
**Result:** Configuration foundation **IMPLEMENTED**. Entitlements/payouts **NOT** implemented.  
**Decision:** **C69** (implements C68 / FC01–FC02 / D-P019-01…04,06,07,13,15 for B1).

---

## Checkpoint

| Item | Actual |
| --- | --- |
| Parent | `0f64731` P019-A |
| Branch | `feature_1` |
| Schema | `finance.0019_faculty_compensation_agreement_foundation` |

## Scope delivered

- `FacultyCompensationAgreement` (+ sequence + change history)
- FIXED / PERCENT_COLLECTIONS validation
- Centre-scoped register/create/revise/activate/deactivate
- FCA-YYYY-#### on activate
- Sidebar **Faculty Compensation**
- No entitlements, payouts, batch agreements, earnings

## Commands / evidence

- Focused tests: `test_faculty_compensation_b1.py`, `test_faculty_compensation_b1a_acceptance.py`
- Browser: `_browser_verify.py` → 84 combinations (see `browser-summary.json`)
- Consolidated pack: `docs/verification/p019-b1a/`

## Stop

**P019-B2 not started.**
