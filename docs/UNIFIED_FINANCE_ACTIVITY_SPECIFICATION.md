# Unified Finance Activity Specification (P020-B2 / C86–C87)

**Status:** Development accepted with P020-B2/B2A.  
**Modules:** `apps/finance/unified_financial_activity.py` + `unified_financial_reporting.py`  
**Parent:** P020-B1 / C85 · freeze `finance.0022`  
**Migrations:** None

---

## 1. Implemented activity catalogue

| Metric | Meaning | Date basis |
| --- | --- | --- |
| UF-STU-GROSS | Gross original student collections | `payment_date` |
| UF-STU-VALID | Valid POSTED student collections | `payment_date` |
| UF-STU-REV | Student reversal adjustments | `reversed_at` IST |
| UF-STU-NET | Gross − rev (may be negative) | mixed |
| UF-EXP-GROSS / VALID / REV / NET | Ordinary ExpensePayment activity | payment_date / reversed_at |
| UF-FC-GROSS / VALID / REV / NET | FacultyCompensationPayout activity | payment_date / reversed_at |
| UF-OUT-VALID | Valid expense + valid faculty | payment_date (compatible scopes) |
| UF-DIFF-CO | Valid student − UF-OUT-VALID | payment_date (fully compatible) |
| UF-DIFF-NET | Stu net − Exp net − FC net | mixed (fully compatible) |

**Deferred:** UF-DIFF-RP; receivables/payables; dashboard UI.

---

## 2. Helper reuse

- Expense: `payment_activity_for_period` (org/membership scope); selected Centre via payment snapshots.
- Faculty: `payout_activity_for_period` / scoped payouts.
- Student: POSTED/`payment_date` / `reversed_at` aware bounds (FI17 unscoped).

---

## 3. Combined metrics

UF-OUT-VALID requires expense+faculty permissions and Centre compatibility.  
UF-DIFF-CO additionally requires student permission and **comparable** populations (org-wide institute-level eligible; membership-scoped Centre totals with legacy student finance → UNAVAILABLE).  
Missing/restricted components never become zero under the combined label.

---

## 4. Reversal semantics

Reversal adjustments are not cash refunds/recoveries. Gross retains original payment_date cohort. Cross-period: Nov gross/net; Dec rev/net negative.

---

## 5. Breakdowns (backend only)

- `valid_payment_mode_breakdown_student`
- `monthly_activity_series` (6-month valid/gross/rev/net; includes zero months)

No charts/UI in B2.

---

## 6. Adopted decisions

UA01–UA25 recorded as **C86**. Acceptance **C87**.
