# P020 Finance Integration — Readiness Note (Read-Only)

**Status:** **P020-A architecture ACCEPTED (C82–C83).** Implementation (**P020-B1+**) still requires separate overall scope authorization.
**Parent:** P019-BA / **C81** (Faculty Compensation development accepted).
**Date:** 6 December 2026.

This document inventories accepted financial capabilities and constraints for P020. Architecture specs live under `docs/UNIFIED_FINANCE_*` and `docs/UNIFIED_FINANCIAL_METRIC_DICTIONARY.md`. It does **not** authorize schema, UI, or application code changes until P020-B1+.

---

## 1. Accepted financial capabilities (current)

| Domain | Capability | Notes |
| --- | --- | --- |
| Student collections | POSTED `Payment` recording | Cash / UPI / Bank / Card |
| Payment reversals | Director reverse with reason | Adjustments ≠ refunds |
| Official receipts | MOT lifecycle | ISSUANCE / EXTERNAL gated |
| Student outstanding fees | Fee Dues portfolio | Confirmed overdue / due today / upcoming / unscheduled / review |
| Fee schedules & follow-ups | Installments + OPEN follow-ups | Operational ACTIVE activation still blocked |
| Ordinary Expense obligations | Approved `Expense` | Centre-scoped; not faculty compensation |
| Expense payments & reversals | `ExpensePayment` POSTED / REVERSED | Separate from student Payment |
| Vendor payables | Current approved unpaid org obligations | As-of IST |
| Employee reimbursements | Employee-funded classification | Separate from vendor |
| Retrospective expense recognition | Historical ORG_ALREADY_PAID path | Labelled separately |
| Recurring Expense tracking | Templates → DRAFT expenses | Estimates excluded until approved |
| Faculty compensation obligations | Approved entitlements | Separate domain (EX20) |
| Faculty payouts & reversals | `FacultyCompensationPayout` | FCPAY; Director reverse |
| Faculty outstanding compensation | Approved − valid POSTED | Current as-of; historical as-of deferred |
| Reporting metric dictionaries | Expense + Faculty Compensation | Distinct labels and date bases |
| Dashboard sections | Collections, Fee Dues, Expense, Faculty Compensation | Unauthorized metrics hidden |
| Centre authorization | Org-wide Dir/Admin; membership-scoped others | Revalidated per request |

---

## 2. Key P020 integration constraints

1. **Preserve EX20** — Faculty compensation must never be posted as, or summed into, ordinary `Expense` / `ExpensePayment` totals.
2. **Prevent double counting** of faculty payouts across expense and compensation views.
3. **Separate approved obligations from recorded movements** (entitlements/expenses ≠ POSTED payouts/payments).
4. **Distinguish current balances from period activity** (as-of stock vs month approval/payment cohorts).
5. **Preserve original transaction and reversal dates** (payment_date vs reversed_at IST).
6. **Do not claim net profit** without a complete approved accounting basis (B10 / FC16 labelling).
7. **Do not infer Centre ownership** for legacy student financial records lacking authoritative Centre association.
8. **Authorize scope before aggregation** — role + Centre membership fail-closed.
9. **Historical as-of reporting remains deferred** unless separately approved.
10. **No silent merge** of Faculty Compensation Overview into Expense Overview without explicit P020 design acceptance.

---

## 3. Explicit non-goals until P020 is authorized

- Combined income / expenditure dashboard
- Institute profit and loss / net profit KPIs
- Cross-domain cash-position inventing
- Schema changes to unify Expense and FacultyCompensation tables
- Production activation of fees, MOT, or storage

---

## 4. Readiness verdict

| Question | Answer |
| --- | --- |
| Are student, expense, and faculty compensation domains separately accepted? | Yes (development) |
| Is EX20 documented and tested? | Yes |
| Is production ready for combined finance? | **No** |
| May P020-A architecture proceed? | **Yes — accepted (C82–C83)** |
| May P020-B1 implementation begin? | **Completed (C84–C85)** |
| May P020-B2 implementation begin? | **No — wait for separate overall scope authorization** |
