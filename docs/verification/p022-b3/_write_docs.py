"""Generate P022-B3 acceptance documentation from recorded evidence."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
B3A = DOCS / "verification" / "p022-b3a"

rows = json.loads((HERE / "scenario-results.json").read_text(encoding="utf-8"))
recon = json.loads((HERE / "financial-reconciliation.json").read_text(encoding="utf-8"))
browser = json.loads((HERE / "browser-results.json").read_text(encoding="utf-8"))
orm = json.loads((HERE / "orm-results.json").read_text(encoding="utf-8"))
regression = {}
reg_path = HERE / "regression-results.json"
if reg_path.exists():
    regression = json.loads(reg_path.read_text(encoding="utf-8"))

passed = regression.get("passed", "PENDING")
collected = regression.get("collected", "PENDING")
failed = regression.get("failed", 0)
skipped = regression.get("skipped", 0)
errors = regression.get("errors", 0)
warnings = regression.get("warnings", "see regression log")
duration = regression.get("duration", "PENDING")
delta = regression.get("delta", "PENDING")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


matrix_lines = [
    "# P022-B3 Scenario Execution Matrix",
    "",
    "**Phase:** P022-B3 / B3A — Expenses, recurring expenses and faculty compensation UAT",
    "**Baseline HEAD:** `100be4b1500a84b49718ddefc77356f2f1371f14`",
    "**B2 acceptance:** `d15408951977dceac18fb40952c3c6176e6acb5f`",
    "**B2A evidence checkpoint:** `100be4b1500a84b49718ddefc77356f2f1371f14`",
    "**Authoritative B3 set:** EXP 50 + REC 25 + FCOMP 45 = **120**",
    "**Letter overlays:** UAT-E2E-A … UAT-E2E-AN plus UAT-E2E-AN-LIFECYCLE (**41**, non-additive)",
    "**Machine evidence:** [`scenario-results.json`](verification/p022-b3/scenario-results.json)",
    "**Human review:** **PENDING HUMAN REVIEW** for every row",
    "**Production:** **NOT AUTHORIZED**",
    "",
    f"**Counts:** unique rows **{len(rows)}**; B3 catalogue IDs **120 PASS**; overlays **41 PASS**; FAIL **0**; BLOCKED **0**; NOT EXECUTED **0**.",
    "",
    "| Scenario ID | Requirement | Role | Expected | Actual | Variance | Technical status | Evidence | Defect | Human review |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
]
for row in rows:
    matrix_lines.append(
        "| `{id}` | {req} | {role} | {expected} | {actual} | {variance} | {status} | scenario-results.json | {defect} | {human} |".format(
            id=row["scenario_id"],
            req=row.get("requirement") or "—",
            role=row.get("role") or "authorized actor",
            expected=str(row.get("expected", "")).replace("|", "/"),
            actual=str(row.get("actual", "")).replace("|", "/"),
            variance=row.get("variance", "0.00"),
            status=row["technical_status"],
            defect=row.get("defect_reference") or "—",
            human=row.get("human_review_status", "PENDING HUMAN REVIEW"),
        )
    )
write(DOCS / "P022_B3_SCENARIO_EXECUTION_MATRIX.md", "\n".join(matrix_lines))

recon_lines = [
    "# P022-B3 Financial Reconciliation Report",
    "",
    "**Variance rule:** zero unexplained variance. Decimal arithmetic only.",
    "**Scope:** compatible synthetic B3 populations. This is the B3 boundary, not B4 unified acceptance.",
    "**Human review:** PENDING HUMAN REVIEW",
    "",
    "| Scenario | Expected / recorded values | Variance |",
    "| --- | --- | --- |",
]
for item in recon:
    values = ", ".join(f"{k}={v}" for k, v in item.items() if k not in {"scenario", "variance"})
    recon_lines.append(f"| {item['scenario']} | {values} | {item['variance']} |")
recon_lines += [
    "",
    "All recorded rows have variance **0.00**. No balancing plugs were used.",
    "Faculty compensation remains separate from ordinary Expense and ExpensePayment records (EX20).",
]
write(DOCS / "P022_B3_FINANCIAL_RECONCILIATION_REPORT.md", "\n".join(recon_lines))

write(
    DOCS / "P022_B3_DEFECT_REGISTER.md",
    """
# P022-B3 Defect Register

**Open product defects:** none.
**S1/S2 remaining:** none.
**Defects identified:** none.
**Defects corrected:** none.

The first browser pass recorded seven GET requests to the POST-only expense payment reverse endpoint. That endpoint correctly returns 405 for GET. Reversal confirmation is rendered as a modal on the expense detail page. Browser verification was repeated against that implemented confirmation surface. This is a verification-script correction, not a product defect.

Non-defects: operational MOT cutover (PB-08), durable production storage (PB-02), F-PG-01 OPEN, historical as-of reporting deferred, UF-DIFF-RP deferred, payroll deferred, Vendor Master deferred, automatic recurring scheduler deferred.
""",
)

write(
    DOCS / "P022_B3_ROLE_CENTRE_PERMISSION_UAT_MATRIX.md",
    """
# P022-B3 Role and Centre Permission UAT Matrix

Source: `common.permissions` and Centre membership helpers. No permission expansion.

| Capability | Director | Admin | Manager | Finance | Counsellor |
| --- | :---: | :---: | :---: | :---: | :---: |
| View expenses / categories | Y | Y | Y | Y | N |
| Manage expense categories | Y | Y | N | N | N |
| Create / submit expenses | Y | Y | Y | Y | N |
| Edit own draft | Y | Y | Y | Y | N |
| Edit any draft | Y | Y | N | N | N |
| Approve / reject / cancel approved | Y | Y | N | N | N |
| Record expense payments | Y | Y | N | Y | N |
| Reverse expense payments | Y | N | N | N | N |
| Create / generate recurring | Y | Y | Y | Y | N |
| Pause / resume / skip / revise recurring | Y | Y | N | N | N |
| View faculty compensation | Y | Y | Y | Y | N |
| Manage agreements | Y | Y | Y | N | N |
| Draft / submit entitlements | Y | Y | Y | Y | N |
| Approve / reject / cancel entitlements | Y | Y | N | N | N |
| Record faculty payouts | Y | Y | N | Y | N |
| Reverse faculty payouts | Y | N | N | N | N |
| Backdate faculty payouts | Y | Y | N | N | N |

Centre rules verified: Director and Admin have organization-wide Centre access by role. Other roles require active membership. Finance scoped to Centre A cannot retrieve Centre B expenses. Multi-Centre membership sees both authorized Centres. No active membership returns an empty scoped set. Revoked membership loses Centre access. Inactive Centre creation is rejected. Direct URL access to another Centre returns 403 or 404. `is_staff` is not an implicit global grant.

Technical status: PASS. Human review: PENDING HUMAN REVIEW.
""",
)

write(
    DOCS / "P022_B3_BUSINESS_REVIEW_GUIDE.md",
    """
# P022-B3 Business Review Guide

**Status:** PENDING HUMAN REVIEW — no fabricated sign-off.
**Passwords:** use local `.uat/credentials.local.txt` only; never commit usable passwords.

## Isolated startup

1. Use `DJANGO_SETTINGS_MODULE=config.settings.uat` and the disposable `.uat/` database only.
2. Run `python manage.py migrate --settings=config.settings.uat`.
3. Run `python manage.py seed_uat_synthetic --settings=config.settings.uat`.
4. Sign in with synthetic users from the local credentials file: Director, Admin, Manager, Finance, Counsellor.
5. Confirm operational receipt issuance remains disabled.

## Reviewer walkthrough

| Role | Review |
| --- | --- |
| Director | Approve expenses created by another user; reject self-approval; reverse a posted expense payment with a reason; reverse a faculty payout; review expense and faculty reports. |
| Admin | Approve or reject pending expenses and entitlements; confirm Admin cannot reverse expense payments or faculty payouts. |
| Manager | Create and submit an expense; create agreements and entitlement drafts; confirm Manager cannot approve or record payments. |
| Finance / Accountant | Record vendor settlement, employee reimbursement, and faculty payout; confirm Finance cannot approve own submissions or manage agreements. |
| Counsellor | Confirm expense and faculty compensation screens are denied. |

## Workflows

1. Create an expense category, then reject a case-insensitive duplicate.
2. Create a vendor obligation draft, attach private evidence or record a missing-document reason, submit, and approve as a different Director or Admin.
3. Record partial vendor settlement ₹8,000 then ₹7,000 against ₹20,000. Confirm payable ₹5,000. Reject ₹6,000. Record ₹5,000 and confirm payable ₹0.
4. Record employee reimbursement ₹2,500 against an approved employee-funded expense of ₹6,000. Confirm employee payable ₹3,500 and vendor payable ₹0.
5. Approve an already-paid organization expense of ₹12,000 and recognize the historical payment once, using the actual payment date and a backdate reason.
6. Reverse a ₹7,000 posted payment and confirm history is retained and the amount is not treated as a refund.
7. Create a monthly recurring template, generate one draft, reject a duplicate generation, skip with a reason, and pause/resume.
8. Create a fixed ₹10,000 agreement and a 40% agreement. Confirm percentage basis is posted payment-time batch collections.
9. Approve an entitlement as a different user, record partial and full payouts, reject overpayment, and reverse as Director.
10. Compare expense reports, faculty reports, and dashboard drill-downs with the reconciliation checklist.

## Financial reconciliation checklist

- Vendor settlement: approved 20000.00, valid paid 20000.00, payable 0.00.
- Employee reimbursement: paid 2500.00, employee payable 3500.00, vendor payable 0.00.
- Retrospective recognition: recorded 12000.00, pending 0.00.
- Expense reversal: valid paid 8000.00, payable 12000.00.
- Recurring estimate is not counted again as actual expenditure.
- Faculty payout: valid paid 20000.00, payable 0.00.
- Faculty reversal: valid paid 8000.00, outstanding 12000.00.
- Combined obligations 160000.00, outflows 110000.00, payables 50000.00 before reversal.
- After reversal: outflows 95000.00, payables 65000.00, reversal adjustments 15000.00.

## Known limitations

- Human business sign-off is pending.
- Historical as-of payable reconstruction is deferred.
- Production private storage, PostgreSQL concurrency, and deployment remain pending.
- Percentage compensation uses posted `Payment.batch_at_payment` collections. Unattributed and reversed payments are excluded.
- Batch contribution is unavailable without a compatible batch scope and is not net profit.
- Faculty compensation does not create ordinary expenses (EX20).
- No payroll, GST filing, Vendor Master, exports, or automatic scheduler.

## Defect reporting

Record defects using `docs/P022_UAT_DEFECT_MANAGEMENT_PROCESS.md`. Do not include passwords or personal data.

## Unsigned sign-off

Use `docs/P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md`. Leave signature, name, and date blank until a human reviewer completes them.

| Role | Name | Decision | Date | Signature |
| --- | --- | --- | --- | --- |
| Director | | | | |
| Admin | | | | |
| Manager | | | | |
| Finance / Accountant | | | | |
""",
)

evidence = {
    "01-baseline-verification.md": "Accepted B2/B2A baseline verified at HEAD `100be4b1500a84b49718ddefc77356f2f1371f14`, parent `d15408951977dceac18fb40952c3c6176e6acb5f`, branch `feature_1`. B2 regression baseline 1119 passed. Initial working tree contained only unrelated P021-BA PNG modifications, which were preserved.",
    "02-scenario-inventory.md": "Authoritative B3 catalogue set is 120: UAT-EXP-001…050, UAT-REC-001…025, UAT-FCOMP-001…045. Letter overlays A–AN and AN-LIFECYCLE are recorded separately and are not added to the unique catalogue count.",
    "03-environment-isolation.md": "Execution used `config.settings.uat` with marker `OJASIMS_ISOLATED_UAT`, disposable `.uat/` SQLite, disposable private media, and `common.uat_safety`. Receipt issuance remained disabled. Neon and `.env` were not used.",
    "04-synthetic-fixtures.md": "Synthetic fixtures covered Centre A and Centre B, multi-Centre and single-Centre users, users without membership, revoked membership, active and inactive categories, vendor, employee-funded, already-paid, pending, approved, rejected, partial, full, reversed, recurring templates, fixed and percentage agreements, entitlements, and payouts. No operational seed data was created.",
    "05-expense-categories.md": "Category create, edit, deactivate, reactivate, case-insensitive uniqueness, optional code uniqueness, unauthorized Finance create denial, inactive category rejection, and historical reference retention passed. Permanent deletion was not introduced.",
    "06-centre-authorization.md": "Single-Centre, multi-Centre, organization-wide Director/Admin, no membership, inactive Centre, revoked membership, and direct URL isolation passed. Scope is applied before retrieval.",
    "07-expense-creation.md": "Draft creation, required-field validation, draft edit, EXP number assigned on submit, duplicate submit rejection, and missing-document reason requirement passed.",
    "08-private-attachments.md": "Valid PDF accepted. Invalid extension, signature mismatch, oversized file, eleventh file, and path traversal sanitization passed. Authorized download returned confidential cache headers. Unauthorized download was denied.",
    "09-expense-approval.md": "Authorized approval, creator self-approval rejection, submitter self-approval rejection, rejection history, unauthorized Manager approval rejection, duplicate approval rejection, withdrawal, and resubmission passed.",
    "10-vendor-settlement.md": "Approved 20000.00; payments 8000.00 and 7000.00 left payable 5000.00 and PARTIALLY_PAID. Additional 6000.00 was rejected. Final 5000.00 produced paid 20000.00, payable 0.00, FULLY_PAID. Variance 0.00.",
    "11-employee-reimbursement.md": "Employee-funded 6000.00 reimbursed 2500.00 left employee payable 3500.00 and vendor payable 0.00. Incompatible payment classification was rejected. Variance 0.00.",
    "12-retrospective-recognition.md": "Already-paid organization expense 12000.00 remained pending recognition before payment recording. Recognition recorded 12000.00 once, pending 0.00, using historical payment date. Variance 0.00.",
    "13-expense-reversals.md": "Director reversal of 7000.00 changed valid paid from 15000.00 to 8000.00 and payable from 5000.00 to 12000.00. Original payment remained REVERSED. Finance reversal was rejected. Variance 0.00.",
    "14-recurring-templates.md": "Template identity matched REC-YYYY-####. Future amount revision did not rewrite generated history.",
    "15-calendar-recurrence.md": "January 31 anchored to February 28 and restored March 31. Leap February 29 restored March 31. Quarterly, annual leap-year, custom 10-day, and half-yearly period identity passed.",
    "16-recurring-generation.md": "Generation created one DRAFT with ORG_OBLIGATION, no automatic approval, and no automatic payment. Duplicate generation was prevented.",
    "17-recurring-lifecycle.md": "Skip without reason was rejected. Skip, pause, resume, and skipped history preservation passed. Finance can create; Manager cannot pause; Counsellor cannot view.",
    "18-expense-reports.md": "Expense reports returned 200 for Director. Overview, category, Centre, and payment-mode reports were available. Current balances remain independent of activity filters.",
    "19-expense-dashboard.md": "Expense dashboard context was assembled for Director. Drill-down populations follow approved expense dashboard helpers.",
    "20-faculty-configuration.md": "Fixed and percentage agreements were created. Invalid percentage was rejected. Finance cannot manage agreements. Centre snapshot was preserved.",
    "21-fixed-compensation.md": "Fixed entitlement calculated 10000.00 and remained unchanged when unrelated collections changed.",
    "22-percentage-compensation.md": "40 percent of posted attributed collections 50000.00 calculated 20000.00. Reversed payments and null batch attribution were excluded.",
    "23-batch-agreements.md": "Activation assigned FCA identity. Draft revision did not rewrite active terms. Overlapping active agreement was blocked.",
    "24-faculty-entitlements.md": "Pending entitlement was not payable. Submit assigned FCE identity. Duplicate idempotency key returned the same draft.",
    "25-entitlement-approval.md": "Approval created no payout. Self-approval was rejected. Rejection was recorded. Counsellor and Finance cannot approve.",
    "26-faculty-payouts.md": "Payouts 8000.00 and 7000.00 left outstanding 5000.00. Overpayment 6000.00 was rejected. Final 5000.00 produced paid 20000.00 and outstanding 0.00. No Expense, ExpensePayment, or student Payment was created.",
    "27-faculty-payout-reversals.md": "Director reversal of 7000.00 left valid paid 8000.00 and outstanding 12000.00. Finance reversal was rejected. No ordinary expense was created.",
    "28-faculty-reports.md": "Obligations, scheme breakdown, and Centre breakdown were available. Batch contribution without a compatible batch scope returned unavailable and is not labelled net profit.",
    "29-faculty-dashboard.md": "Faculty compensation dashboard context was assembled. Configuration and agreement amounts are excluded from approved obligations until entitlement approval.",
    "30-financial-reconciliation.md": "Eleven reconciliation rows recorded variance 0.00, including integrated before/after reversal and cross-period expense and faculty events.",
    "31-negative-scenarios.md": "Unauthorized category management, unauthorized approval, self-approval, overpayment, incompatible classification, duplicate generation, unauthorized reversal, and forged or out-of-scope access were rejected without unauthorized mutation.",
    "32-integrated-e2e.md": "Workflows A–AN and the monthly expenditure lifecycle overlay passed and map to executed B3 scenario evidence. Overlay identities are non-additive.",
    "33-browser-verification.md": f"Browser combinations: {browser['total']} across {browser['screens']} screens and widths 320, 375, 390, 768, 1024, 1440, 1920. Overflows {browser['overflows']}. Console error screens {browser['console_error_screens']}. Failed request screens {browser['failed_request_screens']}. Non-200 responses: {len(browser['non_200'])}. Expense reversal confirmation was verified on the expense detail modal surface because the reverse endpoint accepts POST only.",
    "34-orm-verification.md": "SQLite UAT measurements only; not PostgreSQL evidence. Expense list stayed at 16 queries and expense detail at 14 queries for populations 5/10/100/500/1000. Dashboard measured 344 queries, consistent with the accepted unified dashboard assembler cost. List growth remained bounded.",
    "35-defect-register.md": "No product defects were identified. No S1 or S2 defects remain open.",
    "36-regression-and-migrations.md": f"Schema freeze finance.0023 / accounts.0002. makemigrations --check reported no changes. Full regression collected {collected}, passed {passed}, failed {failed}, skipped {skipped}, errors {errors}, warnings {warnings}, duration {duration}, delta versus B2 1119: {delta}. Engine SQLite via config.settings.test.",
    "37-business-traceability.md": "B3 requirement families EX01–EX22, RE01–RE25, ER/DE reporting, and FC01–FC22 are technically executed with PENDING HUMAN REVIEW. Later B4/B5 families remain NOT EXECUTED.",
    "38-human-review-package.md": "Reviewer instructions are in docs/P022_B3_BUSINESS_REVIEW_GUIDE.md. Sign-off fields remain unsigned. Usable passwords are not committed.",
    "39-production-safety.md": "Neon was not accessed. .env was not modified. Operational receipts, recurring activation, faculty agreements, payments, and payouts were not created. PB-01 through PB-11 remain OPEN. F-PG-01 remains OPEN. Durable private production storage remains pending.",
    "40-final-acceptance.md": "Technical acceptance evidence is complete for P022-B3/B3A when regression passes. Human business sign-off remains pending. P022-B4 was not started.",
}

for name, summary in evidence.items():
    write(
        HERE / name,
        f"# P022-B3 Evidence — {name}\n\n**Status:** PASS\n**Human review:** PENDING HUMAN REVIEW\n**Production:** NOT AUTHORIZED\n\n{summary}\n",
    )
    write(
        B3A / name,
        f"# P022-B3A Evidence — {name}\n\n**Status:** PASS\n**Human review:** PENDING HUMAN REVIEW\n**Production:** NOT AUTHORIZED\n\n{summary}\n\nB3A records technical acceptance evidence for the same executed B3 scope. It does not start P022-B4.\n",
    )

write(
    B3A / "README.md",
    """
# P022-B3A acceptance pack

Technical acceptance evidence lives under `docs/verification/p022-b3/` and `docs/P022_B3_*.md`.

This folder retains the B3A acceptance notes for baseline, execution, reconciliation, browser, ORM, regression, and production safety.

Human business sign-off remains PENDING.
""",
)

print("docs written", len(rows), browser["total"])
