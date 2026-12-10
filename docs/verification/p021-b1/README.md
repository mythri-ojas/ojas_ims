# P021-B1 / P021-B1A — Authentication Security Remediation

**Decisions:** C99 (implementation), C100 (acceptance)  
**Baseline:** P021-A `e94f870…`  
**Schema:** `accounts.0002_login_throttle_foundation` (additive)  
**Production:** NOT AUTHORIZED  

## Evidence index

| File | Content |
| --- | --- |
| `01-baseline-verification.md` | P021-A checkpoint |
| `02-implementation-summary.md` | Controls delivered |
| `03-acceptance-matrix.md` | ~153 scenarios + 20 E2E |
| `04-browser-verification.md` | 70 combinations |
| `05-orm-migrations-regression.md` | ORM + migrate + suite |
| `06-findings-traceability.md` | F-AUTH-01 / F-SESS-01 |
| `REGRESSION.txt` | Command evidence |
| `browser-summary.json` | Browser totals |
| `orm-measurements.txt` | Query counts |
| `_browser_verify.py` / `_orm_measure.py` | Harnesses |
