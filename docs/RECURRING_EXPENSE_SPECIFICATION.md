# Recurring Expense Specification (P018-B5)

**Status:** Implemented and accepted under **C61–C62**.
**Parent:** `docs/EXPENSE_MANAGEMENT_SPECIFICATION.md` (EX13)
**Decisions:** RE01–RE25 (auto-accepted C61); acceptance C62.
**Migration:** `finance.0018_recurring_expense_foundation`
**Services:** `apps/finance/recurring_expenses.py`, `recurring_schedule.py`
**Evidence:** `docs/verification/p018-b5a/`

---

## 1. Purpose

Centre-scoped recurring expense **planning and operational tracking** for rent, utilities, subscriptions, maintenance, and similar obligations.

Templates are **not**:

- Approved financial liabilities
- Payments
- Independent cash-movement records

Generated expenses use the existing Expense → approval → payment stack.

---

## 2. Approved rules (RE01–RE25)

| ID | Rule |
| --- | --- |
| RE01 | Dynamic recurring expense master |
| RE02 | Organization-wide `REC-YYYY-####` |
| RE03 | Mandatory Centre association |
| RE04 | Director/Admin/Manager/Accountant create (scoped) |
| RE05 | Director/Admin manage template configuration |
| RE06 | Monthly / Quarterly / Half-yearly / Annually / Custom days |
| RE07 | Fixed or Variable amount |
| RE08 | Manual expense generation only |
| RE09 | No automatic payments |
| RE10 | Existing expense approval mandatory |
| RE11 | Duplicate occurrence generation blocked |
| RE12 | Upcoming due tracking (derived) |
| RE13 | Dynamic overdue tracking (derived) |
| RE14 | Skip with Director/Admin + mandatory reason |
| RE15 | Director/Admin pause/resume |
| RE16 | No permanent deletion |
| RE17 | Preserve historical occurrences |
| RE18 | Amount revisions affect future ungenerated only |
| RE19 | Due date revisions affect future ungenerated only |
| RE20 | Existing supporting document workflow on generated Expense |
| RE21 | Main dashboard integration deferred to B7 |
| RE22 | No background scheduler in R1 |
| RE23 | Centre authorization mandatory |
| RE24 | Faculty compensation excluded |
| RE25 | Export deferred |

---

## 3. Models

### RecurringExpenseSequence

Annual `REC-YYYY-####` allocator (`select_for_update`).

### RecurringExpense

Template: number, centre (+snapshots), category (+snapshots), title, description, vendor, amount_type, expected_amount, frequency, custom_interval_days, schedule_anchor_date, start_date, end_date, next_due_date, status (`ACTIVE`/`PAUSED`/`RETIRED`), audit actors/timestamps.

### RecurringExpenseOccurrence

Stable period identity: `period_key`, `series_index`, due dates, expected snapshot, status (`PENDING`/`GENERATED`/`SKIPPED`), optional OneToOne `Expense`, skip/generate metadata. Unique `(recurring, period_key)` and `(recurring, series_index)`.

### RecurringExpenseChangeHistory

Append-only CREATED / CONFIG_REVISED / PAUSED / RESUMED / RETIRED with reason and config snapshots. Pause intervals drive eligibility.

---

## 4. Scheduling

Asia/Kolkata business dates. Anchor day preserved across month-ends (31 Jan → 28/29 Feb → 31 Mar). Custom = positive day interval. Bounded computation; no unlimited materialization.

Upcoming / Due Today / Overdue are **derived** classifications, not stored statuses.

---

## 5. Generation

Authorized actor selects an eligible occurrence → creates **DRAFT** `Expense` via `create_expense_draft` with `ORG_OBLIGATION`. No `ExpensePayment`, no EXPPAY. Atomic; idempotent on repeat. GET never mutates.

Rejected/cancelled generated expenses retain the occurrence link; no automatic replacement.

---

## 6. Permissions

| Capability | Director | Admin | Manager | Accountant | Counsellor |
| --- | --- | --- | --- | --- | --- |
| View / create / generate | Y | Y (scoped) | Y (scoped) | Y (scoped) | N |
| Edit / pause / resume / skip | Y | Y (scoped) | N | N | N |

Centre scope uses accepted Centre Foundation helpers (`user_has_org_wide_centre_access` for Director/Admin per CF policy — not a new Admin bypass).

---

## 7. Financial separation

| Layer | Meaning |
| --- | --- |
| Expected amount | Planning estimate |
| Generated Expense | Draft/submitted transaction |
| Approved Expense | Approved obligation |
| POSTED ExpensePayment | Recognized payment |
| Reversal | Correction of payment record |

Do not sum template estimates into actual expenditure. Do not double-count occurrence + expense amounts. EX07 semantics unchanged.

---

## 8. UI

Expenses module → **Recurring** workspace (`/expenses/recurring/`). Summary cards, register filters, create/edit forms with non-persisted schedule preview, detail with outstanding periods, occurrence history, linked expense approval/payment status, lifecycle history.

---

## 9. Out of scope (STOP)

- P018-B6 advanced register/reporting — **ACCEPTED (C64)**; recurring estimates remain excluded from OBL/PAY metrics
- P018-B7 dashboard KPIs
- Faculty compensation (P019)
- Background schedulers
- Exports
- Push / merge / deploy
