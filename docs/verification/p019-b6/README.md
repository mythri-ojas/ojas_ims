# P019-B6 — Faculty Compensation Dashboard Integration

**Phase:** Implementation + evidence  
**Decisions:** C79 (FD01–FD25)  
**Schema:** `finance.0022` (no new migration)  
**Parent checkpoint:** P019-B5A `47f1a9b1c9c74558011c3e87d37d6ca592b4f772`

## Deliverables

| Item | Path |
| --- | --- |
| Assembler | `apps/finance/faculty_compensation_dashboard.py` |
| Dashboard wire | `apps/core/dashboard.py`, `apps/core/templates/core/dashboard.html` |
| Spec | `docs/FACULTY_COMPENSATION_DASHBOARD_SPECIFICATION.md` |
| Unit / recon / ORM tests | `apps/finance/tests/test_faculty_compensation_dashboard_b6.py` |
| Browser | `_browser_verify.py` → `browser-summary.json`, `screenshots/` |
| ORM | `_orm_measure.py` → `orm-measurements.json`, `orm-summary.csv` |

## ORM (flat)

| Population | Helper queries | Dashboard queries | Budget |
| --- | ---: | ---: | ---: |
| 0 | 29 | 114 | 129 |
| 10 | 29 | 114 | 129 |
| 100 | 29 | 114 | 129 |
| 500 | 29 | 114 | 129 |
| 1000 | 29 | 114 | 129 |

## Browser

12 states × 7 widths = **84** combinations. Overflows **0**. Console errors **0**.

## Production safety

No Neon, no `.env` change, no push/merge/deploy. ISSUANCE / EXTERNAL remain blocked. Optional payout proofs remain deferred (D-P019-08).
