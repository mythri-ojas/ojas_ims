# P022-B1 Business Review Guide

**Phase:** P022-B1 / B1A — human business review (not engineering-only)  
**Audience:** Business UAT Lead / Module Owners / Director  
**Human review status:** **PENDING HUMAN REVIEW**  
**Passwords:** **Not included.** Use local `.uat/credentials.local.txt` on an authorized workstation only.  
**Production:** **NOT AUTHORIZED**

---

## 1. What technical PASS means

Engineering recorded technical PASS for the B1 candidate set (**165** IDs) via:

- `apps/core/tests/test_p022_b1_operations_uat.py` representative scenarios
- Named module regression suites for the same requirement classes
- Evidence under `docs/verification/p022-b1/`

Technical PASS **does not** equal business acceptance. Every row remains **PENDING HUMAN REVIEW** until a human marks the business review decision.

---

## 2. Review scope (B1)

Confirm business acceptability of:

1. Login / logout / inactive denial behavior (no MFA expected in R1)
2. Operations dashboard KPI meaning vs live synthetic population
3. Enquiry create / edit / search / filter / follow-up workspace
4. Course master create / unique 2-letter code / active flag
5. Faculty master and batch eligibility behavior
6. Batch numbering, capacity hard-stop, lifecycle statuses
7. Admission numbering, conversion, cancel rules, initial payment + overpay block
8. Role denials (especially Finance vs ops manage; Director-only admission cancel)

Out of this review wave: deep payments/receipts/dues/expense/FC/unified finance (later phases), though some dashboard finance tiles have technical class coverage only.

---

## 3. How to review (safe procedure)

1. Confirm isolated UAT: `DJANGO_SETTINGS_MODULE=config.settings.uat`, disposable `.uat/` DB only.
2. Obtain credentials from `.uat/credentials.local.txt` locally — **do not paste passwords into tickets, chat, or git**.
3. Walk the screens listed in `docs/verification/p022-b1/_browser_verify.py` (or the business-review checklist below).
4. For each module, attempt one **denied** path as Finance or other restricted role.
5. Record human decisions on the scenario matrix / sign-off template — leave unsigned if not accepted.
6. Log defects per [`P022_UAT_DEFECT_MANAGEMENT_PROCESS.md`](P022_UAT_DEFECT_MANAGEMENT_PROCESS.md).

---

## 4. Suggested walkthrough checklist

| # | Screen / action | Suggested role | Pass look-for |
| ---: | --- | --- | --- |
| 1 | Login / logout | Director | Lands on authorized home; logout ends session |
| 2 | Dashboard KPIs | Director | Counts match known synthetic population |
| 3 | Enquiry create + invalid mobile | Counsellor | Valid saves; invalid rejected |
| 4 | Enquiry search / status filter | Counsellor | Expected rows appear |
| 5 | Enquiry follow-ups | Counsellor | Workspace loads overdue/open items |
| 6 | Course create duplicate code | Admin/Manager | Duplicate rejected |
| 7 | Faculty eligibility for batch | Manager | Only linked active faculty |
| 8 | Batch create + capacity | Manager | Over-capacity blocked |
| 9 | Direct admission + number | Admin | `ADM-YYYY-####` |
| 10 | Convert enquiry | Admin/Manager/Director | Enquiry becomes Converted; one admission |
| 11 | Cancel with payment | Director | Blocked while payments exist |
| 12 | Cancel unpaid | Director | Allowed |
| 13 | Finance → enquiry create | Finance | Denied |
| 14 | Manager → admission cancel | Manager | Denied |

---

## 5. Documents to annotate

- [`P022_B1_SCENARIO_EXECUTION_MATRIX.md`](P022_B1_SCENARIO_EXECUTION_MATRIX.md)
- [`P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md`](P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md) (module wave — unsigned until human accepts)
- [`P022_B1_DEFECT_REGISTER.md`](P022_B1_DEFECT_REGISTER.md)

---

## 6. Hard statements

**DO NOT SHARE OR COMMIT PASSWORDS.**  
**HUMAN BUSINESS REVIEW PENDING.**  
**PRODUCTION NOT AUTHORIZED.**
