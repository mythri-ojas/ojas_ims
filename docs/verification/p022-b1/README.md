# P022-B1 Verification Pack

**Phase:** Institute operations UAT (P022-B1 / B1A)  
**Acceptance:** C113 (technical)  
**Baseline HEAD:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Parent:** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Schema:** `finance.0023` / `accounts.0002`  
**Pre-B1 regression baseline:** **1101** passed  
**B1 harness:** `apps/core/tests/test_p022_b1_operations_uat.py` (~9 tests)  
**Post-B1 full regression:** **PENDING_FILL**  
**Browser pack:** **PENDING_FILL** (`_browser_verify.py`)  
**ORM pack:** **PENDING_FILL** (`_orm_verify.py`)  
**Human review:** **PENDING HUMAN REVIEW**  
**Business UAT sign-off:** NOT CLAIMED  
**Production:** **NOT AUTHORIZED**  
**PB-01…PB-11:** OPEN

## Evidence index (01–26)

| # | File | Status |
| --- | --- | --- |
| 01 | [01-baseline-verification.md](01-baseline-verification.md) | PASS |
| 02 | [02-scenario-count-reconciliation.md](02-scenario-count-reconciliation.md) | PASS |
| 03 | [03-io-controls-package.md](03-io-controls-package.md) | PASS |
| 04 | [04-auth-scenarios.md](04-auth-scenarios.md) | PASS |
| 05 | [05-dashboard-kpi.md](05-dashboard-kpi.md) | PASS |
| 06 | [06-enquiry-scenarios.md](06-enquiry-scenarios.md) | PASS |
| 07 | [07-course-scenarios.md](07-course-scenarios.md) | PASS |
| 08 | [08-faculty-scenarios.md](08-faculty-scenarios.md) | PASS |
| 09 | [09-batch-scenarios.md](09-batch-scenarios.md) | PASS |
| 10 | [10-admission-scenarios.md](10-admission-scenarios.md) | PASS |
| 11 | [11-role-permission-matrix.md](11-role-permission-matrix.md) | PASS |
| 12 | [12-operational-reconciliation.md](12-operational-reconciliation.md) | PASS |
| 13 | [13-scenario-execution-matrix.md](13-scenario-execution-matrix.md) | PASS |
| 14 | [14-e2e-overlay-coverage.md](14-e2e-overlay-coverage.md) | PASS |
| 15 | [15-defect-register.md](15-defect-register.md) | PASS |
| 16 | [16-environment-isolation.md](16-environment-isolation.md) | PASS |
| 17 | [17-synthetic-users-and-data.md](17-synthetic-users-and-data.md) | PASS |
| 18 | [18-browser-verification.md](18-browser-verification.md) | PENDING_FILL |
| 19 | [19-orm-verification.md](19-orm-verification.md) | PENDING_FILL |
| 20 | [20-regression-and-migrations.md](20-regression-and-migrations.md) | PENDING_FILL |
| 21 | [21-schema-freeze.md](21-schema-freeze.md) | PASS |
| 22 | [22-production-safety.md](22-production-safety.md) | PASS |
| 23 | [23-business-review-guide.md](23-business-review-guide.md) | PREPARED |
| 24 | [24-human-review-status.md](24-human-review-status.md) | PENDING HUMAN REVIEW |
| 25 | [25-documentation-crosslinks.md](25-documentation-crosslinks.md) | PASS |
| 26 | [26-final-acceptance.md](26-final-acceptance.md) | ACCEPTED |

## Helpers / machine evidence

| Artifact | Purpose |
| --- | --- |
| `scenario-results.json` | Technical PASS records from B1 TestCase harness |
| `_browser_verify.py` | Isolated UAT Playwright pack |
| `_orm_verify.py` | Isolated UAT SQLite ORM smoke |
| `screenshots/` | Created by browser script when run |
| `browser-results.json` / `orm-results.json` | **PENDING_FILL** until scripts executed |

## Authoritative docs

- `docs/P022_B1_INSTITUTE_OPERATIONS_UAT_REPORT.md`
- `docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md`
- `docs/P022_B1_OPERATIONAL_RECONCILIATION_REPORT.md`
- `docs/P022_B1_ROLE_PERMISSION_UAT_MATRIX.md`
- `docs/P022_B1_DEFECT_REGISTER.md`
- `docs/P022_B1_BUSINESS_REVIEW_GUIDE.md`
- `docs/P022_B1_FINAL_ACCEPTANCE_REPORT.md`

## Notes

- Unrelated preserved PNGs: `docs/verification/p021-ba/pdf-pages/long_receipt_p1.png`, `void_receipt_p1.png`.
- Do not commit `.uat/credentials.local.txt` or paste passwords into evidence.
