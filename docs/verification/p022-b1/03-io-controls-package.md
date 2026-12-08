# P022-B1 Evidence — IO01–IO40 controls (D-P022-05)

**File:** `03-io-controls-package.md`  
**Status:** PASS (technical)  
**Phase:** P022-B1 / B1A  
**Authoritative definitions:** `docs/P022_B1_INSTITUTE_OPERATIONS_UAT_REPORT.md` §4; `docs/DECISION_LOG.md` D-P022-05 / C113  
**Baseline HEAD (pre-B1):** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Acceptance HEAD:** `0609c90e938d28862e5de53dd01283c08b598609`  
**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED

## Summary

All **IO01–IO40** controls verified against repository definitions. Definitions were **not** rewritten. Mapping uses B1 suite direct records and requirement-class coverage in `docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md`.

## IO → evidence map

| ID | Control (authoritative short form) | Technical | Primary evidence |
| --- | --- | --- | --- |
| IO01 | Valid login; invalid/unknown/inactive denial; logout | PASS | UAT-AUTH-001…004, 015; P021 auth suites |
| IO02 | Seven `User.Role` values; authorized dashboard access | PASS | UAT-AUTH-010, 020; role matrix |
| IO03 | Operations dashboard renders for permitted roles | PASS | UAT-DASH-010 |
| IO04 | Ops KPI tiles reconcile to authoritative queries | PASS | UAT-DASH-001…005; reconciliation report |
| IO05 | Enquiry create + field/mobile validation | PASS | UAT-ENQ-001…003; enquiry module tests |
| IO06 | Enquiry edit persistence | PASS | UAT-ENQ-010 |
| IO07 | Enquiry search | PASS | UAT-ENQ-015 |
| IO08 | Enquiry status (and related) filters | PASS | UAT-ENQ-020 |
| IO09 | Enquiry follow-up workspace | PASS | UAT-ENQ-025; enquiry follow-up tests |
| IO10 | Course create | PASS | UAT-COURSE-001 |
| IO11 | Course code uniqueness / format validation | PASS | UAT-COURSE-005, 006 |
| IO12 | Course activate/deactivate gating | PASS | UAT-COURSE-010 |
| IO13 | Faculty create / course-linked eligibility | PASS | UAT-FAC suite / faculty master tests |
| IO14 | Inactive faculty excluded from eligibility | PASS | UAT-FAC / faculty eligibility tests |
| IO15 | Batch create and batch-number generation | PASS | UAT-BATCH create/number scenarios |
| IO16 | Unique batch-number allocator | PASS | UAT-BATCH-005 |
| IO17 | Invalid batch date/time duration rejected | PASS | UAT-BATCH negative duration cases |
| IO18 | Batch capacity enforcement | PASS | UAT-BATCH-020 / 021 |
| IO19 | Batch lifecycle scheduled→ongoing→completed | PASS | UAT-BATCH lifecycle scenarios |
| IO20 | Admission number format `ADM-YYYY-####` | PASS | UAT-ADM-005 |
| IO21 | Direct admission create | PASS | UAT-ADM-001 |
| IO22 | Enquiry → admission conversion | PASS | UAT-ADM-015 |
| IO23 | Course/batch consistency; completed-batch reject | PASS | UAT-ADM-010, 011 |
| IO24 | No duplicate admission for same enquiry | PASS | UAT-ADM-016 |
| IO25 | Negative / invalid agreed fee rejected | PASS | UAT-ADM-022 |
| IO26 | Cancel rules: Director; blocked when payments exist | PASS | UAT-ADM-025…028 |
| IO27 | Historical FK preserved after master deactivate | PASS | UAT-COURSE-012; faculty lifecycle |
| IO28 | Optional initial payment; overpay rolls back | PASS | UAT-ADM-020, 021 |
| IO29 | Server-side role denials | PASS | UAT-AUTH-021; UAT-ENQ-030; UAT-COURSE-015 |
| IO30 | CSRF on state-changing ops forms | PASS | AUTH/CSRF class coverage + module suites |
| IO31 | Unauthorized URL / role negative paths | PASS | Role matrix negatives; AUTH/ENQ denials |
| IO32 | List/register filters for batch/admission | PASS | UAT-ADM-030; batch/admission list tests |
| IO33 | Responsive screens at approved widths | PASS | Browser pack 140/140; evidence 19 |
| IO34 | Isolated UAT / synthetic data only (no Neon) | PASS | `config.settings.uat`; evidence 16; cleanup |
| IO35 | Live MOT / operational receipt issuance blocked | PASS | Issuance flags False; PB-08 preserved |
| IO36 | Schema freeze; additive-only if authorized | PASS | `finance.0023` / `accounts.0002`; makemigrations check |
| IO37 | Automated regression under test settings green | PASS | 1110 passed; REGRESSION.md |
| IO38 | Scenario evidence under `docs/verification/p022-b1/` | PASS | This pack + matrix JSON |
| IO39 | Integrated ops journeys / letter E2E overlays | PASS | E2E overlays in suite; non-additive to 565 |
| IO40 | Human business review required; unsigned ≠ accepted | PASS (control) | Business review guide; unsigned templates; **PENDING HUMAN REVIEW** |

## Notes

- Do not treat technical PASS as business sign-off.
- Unrelated preserved PNGs: `docs/verification/p021-ba/pdf-pages/long_receipt_p1.png`, `void_receipt_p1.png`.
