# P022-B4/B4A Unified Financial Reporting and Management UAT Report

**Status:** TECHNICAL EXECUTION COMPLETE  
**Human business review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED  
**Baseline:** P022-B3 acceptance `b818d85a8ab4186e9aecae29840de9561919a3ce`  
**Decisions:** D-P022-08, D-P022-09, C116  

## Scope

P022-B4 validated the executive dashboard, unified finance overview, financial activity, receivables and payables, Centre comparison, reversal adjustments, Financial Action Centre metrics, date filters, Centre filters, role permissions, reporting-scope compatibility, six-month trends, exact drill-downs, and financial reconciliation.

No new product module was introduced. Approved P020 calculations remain authoritative.

## Revised risk-based verification

The owner-approved policy prioritized accurate business functionality, reused valid B1/B2/B3 evidence for unchanged shared requirements, used targeted tests, reduced repetitive browser and large-volume ORM checks, and recorded deferred noncritical coverage separately. Mandatory financial calculation, authorization, isolation, migration, and integrity checks were executed. Skipped or deferred checks are not recorded as PASS.

## Environment

Isolated UAT used `config.settings.uat`, disposable `.uat/` SQLite, and private media under `.uat/media`. The database engine was SQLite and `OJASIMS_ENVIRONMENT` was `OJASIMS_ISOLATED_UAT`. Operational receipt issuance remained disabled. Neon was not accessed. `.env` was not modified.

Scenario services ran under `config.settings.test` with an in-memory SQLite database. Regression execution set `DJANGO_SETTINGS_MODULE=config.settings.test` explicitly so `config.settings.uat` could not leak into the suite.

## Scenario coverage

| Set | Result |
| --- | --- |
| UAT-UFIN-001…050 | 50 TECHNICAL PASS |
| Shared AUTH / DASH / CENTRE / E2E reused from accepted prior evidence | PASS where prior evidence recorded PASS |
| UAT-DASH-019, UAT-DASH-020, UAT-E2E-015, UAT-DAY-09 | TECHNICAL PASS from B4 execution |
| FAIL / BLOCKED / NOT EXECUTED among executed B4 rows | 0 |

Evidence: `docs/verification/p022-b4/scenario-results.json` and `docs/P022_B4_SCENARIO_EXECUTION_MATRIX.md`.

## Financial verification summary

Mandatory organization-wide synthetic example reconciled with zero variance:

- Student collections ₹2,00,000.00
- Valid ordinary expense payments ₹70,000.00
- Valid faculty payouts ₹40,000.00
- Consolidated recorded outflows ₹1,10,000.00
- Collection-outflow difference ₹90,000.00
- Current student receivables ₹75,000.00
- Vendor payables ₹30,000.00
- Employee reimbursement payables ₹5,000.00
- Faculty payables ₹20,000.00
- Consolidated current payables ₹55,000.00

After reversals of student ₹10,000.00, ordinary expense ₹5,000.00, and faculty payout ₹5,000.00, the mandatory figures were ₹1,90,000.00, ₹65,000.00, ₹35,000.00, ₹1,00,000.00, difference ₹90,000.00, receivables ₹85,000.00, and consolidated payables ₹65,000.00. Later Centre B isolation fixtures and ORM population payments were excluded from those mandatory totals by explicit subtraction of the known extra amounts.

Outstanding distribution reconciled exactly: overdue ₹20,000.00 + due today ₹10,000.00 + upcoming ₹25,000.00 + unscheduled ₹15,000.00 + review required ₹5,000.00 = ₹75,000.00. Review-required balances were excluded from confirmed overdue.

EX20 separation was preserved. Faculty payouts were not counted as ordinary expense payments. Pending approvals, retrospective recognition pending, and recurring estimates remained outside approved payables and actual payments.

Centre-specific student collections and receivables returned UNAVAILABLE with amount `None`. Forged Centre identifiers, revoked membership, inactive Centre membership, missing membership, and counsellor access based on role rather than `is_staff` were restricted without disclosing amounts.

UF-DIFF-CO is labelled as a recorded movement figure, not earnings, bank balance, available cash, accounting cash flow, or net profit. UF-DIFF-RP remains DEFERRED with amount `None`.

## Date filters

Today, This Week, This Month, Last Month, Financial Year, and Custom Range resolved on Asia/Kolkata business dates. Week start is Monday. Financial year starts 1 April. Current-period activity ends at the business date. Last-month student collections for current-day fixtures were ₹0.00. Current receivables and vendor payables remained independent of the activity period. An inverted custom range returned UNAVAILABLE with amount `None`.

## Dashboard and reports

Director dashboard and finance report pages rendered. Report pages for overview, student collections, expense payments, faculty payouts, outflows, receivables, payables, Centre comparison, and reversals returned HTTP 200 for the authorized director. Student collection drill-down totalled ₹2,00,000.00 before reversal. Search for the collector preserved that population. Payment ordering was stable by payment date and identifier descending. Anonymous report access redirected or denied.

Centre comparison without a selected Centre asks for an explicit Centre selection. With Centre A selected, the comparison showed Centre identity, expense, faculty, outflows, vendor, reimbursement, faculty payables, and total payables, and stated that student Centre collections and receivables are unavailable without reliable Centre attribution.

## Six-month trends

The student activity series contained six calendar months. Months before the current month were ₹0.00 for the authorized synthetic population. The current month included valid posted activity through the business date. After reversal, the current-month reversal amount was ₹10,000.00.

## Browser verification

Representative screens: executive dashboard, consolidated overview, financial activity, receivables, payables, Centre comparison, and reversal adjustments, at 375px, 768px, and 1440px. Result: 21/21 HTTP 200, overflow 0, console errors 0, failed requests 0. Pages were requested with GET. POST-only mutation endpoints were not opened with GET.

An additional Centre comparison check at 1440px with Centre A selected returned HTTP 200, overflow 0, console errors 0, failed requests 0.

## ORM verification

SQLite measurements only. Unified reporting used 294 queries for the small population, 212 queries after additional payments near population 13, and 221 queries at population 100. Query counts stayed bounded. Populations of 500 and 1000 were not required because no scaling defect was suspected. PostgreSQL performance is not claimed. Existing approved query budgets were not increased.

## Defects

No confirmed product defect required a compatible code correction. Harness fixture corrections were limited to the UAT test itself.

## Human business review instructions

Review `docs/P022_B4_FINANCIAL_RECONCILIATION_REPORT.md`, the scenario matrix, and the retained screenshots under `docs/verification/p022-b4/screenshots/`. Confirm that collection-outflow difference is understood as a recorded movement figure, that Centre-specific student metrics remain unavailable, and that EX20 separation matches business expectation. Record sign-off on the existing unsigned business review template. This technical execution does not constitute human business acceptance.

## Deferred coverage

- Browser widths other than 375, 768, and 1440, except the selected-Centre comparison at 1440.
- ORM populations of 500 and 1000.
- PostgreSQL performance and concurrency.
- Human business sign-off.
- Production infrastructure verification.

## Production safety

PB-01 through PB-11 remain open. F-PG-01 remains open. Operational MOT issuance and operational fee-schedule activation remain blocked. Student Centre attribution was not backfilled. Historical as-of reporting, UF-DIFF-RP, general ledger, profit and loss, financial exports, and payroll were not implemented.
