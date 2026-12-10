# 02 — Requirements Traceability

Full matrix: `docs/P020_REQUIREMENTS_TRACEABILITY_MATRIX.md`.

## Checkpoint coverage

| Family | Scope | Status |
| --- | --- | --- |
| FI01–FI25 | Architecture invariants | Implemented / verified |
| UD* | Dashboard / Action Centre (B5) | Implemented / verified |
| UR01–UR30 | Consolidated reports / drill-downs (B6) | Implemented / verified |
| UF-DIFF-RP | Receivables−payables difference | **Deferred** |
| Historical as-of balances | Balance history | **Deferred** |
| Student Centre attribution | FI17 | Unavailable (correct) |
| Exports CSV/XLSX/PDF | Reporting | **Deferred** |
| GL / bank / P&L / payroll / tax | Out of R1 P020 | **Deferred** |

## Test anchors

- `apps/finance/tests/test_p020_ba_acceptance.py` — 400 matrix + E2E A–AH
- Prior phase suites: `test_unified_financial_*_b*a_acceptance.py`
- ORM: `test_p020_ba_orm_budget.py`
