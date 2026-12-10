# Unified Finance Integration Specification (P020-A / C82)

**Status:** Architecture accepted. Implementation starts only with P020-B1 authorization.  
**Objective:** Unified financial *management reporting* across student collections, ordinary expenses, and faculty compensation — without replacing transaction services, without a GL/ERP, and without misleading profit/cash claims.

---

## 1. Business objective

Integrate reporting for:

- Student collections, reversals, outstanding fees, schedules, follow-ups  
- Ordinary expense obligations, payments, reversals, vendor/employee payables, retrospective recognition, recurring planning  
- Faculty compensation obligations, payouts, reversals, outstanding  
- Existing dashboard finance sections  

**Non-goals:** Duplicate transaction models; general ledger; bank reconciliation; opening balances; payroll/PF/ESI/TDS/GST; historical as-of reconstruction; production activation.

---

## 2. Adopted FI decisions (mapped to Decision Log C82)

| ID | Decision | Status |
| --- | --- | --- |
| FI01 | Valid student collections = POSTED `Payment` | Adopted |
| FI02 | Valid ordinary expense payments = POSTED `ExpensePayment` | Adopted |
| FI03 | Valid faculty payouts = POSTED `FacultyCompensationPayout` | Adopted |
| FI04 | Preserve EX20 faculty compensation separation | Adopted |
| FI05 | Approved obligations ≠ recorded settlements | Adopted |
| FI06 | Reversals preserve originals; reported separately; not cash refund | Adopted |
| FI07 | Current balances independent of activity-period filters | Adopted |
| FI08 | Pending approvals are not approved obligations | Adopted |
| FI09 | Recurring estimates are not actual expenditure | Adopted |
| FI10 | Retrospective recognition must not create duplicate financial movement | Adopted |
| FI11 | Employee reimbursements separately identifiable | Adopted |
| FI12 | Historical as-of reporting remains deferred | Adopted |
| FI13 | Monetary calculations use Decimal | Adopted |
| FI14 | Business dates use Asia/Kolkata | Adopted |
| FI15 | Financial year 1 Apr – 31 Mar | Adopted |
| FI16 | Authorization scope applies before aggregation | Adopted |
| FI17 | Legacy student finance Centre ownership must not be inferred | Adopted |
| FI18 | Unauthorized/unavailable information is not zero | Adopted |
| FI19 | Report totals reconcile with exact drill-down populations | Adopted |
| FI20 | Unified financial reporting is read-only | Adopted |
| FI21 | Recorded financial movement is not bank balance | Adopted |
| FI22 | Collection less expenditure is not net profit | Adopted |
| FI23 | Existing transaction services remain authoritative | Adopted |
| FI24 | Operational financial activation remains blocked | Adopted |
| FI25 | Production deployment requires separate authorization | Adopted |

**Conflicts with prior approved architecture:** None material. Aligns with EX20, ER17, FC historical deferral, Centre Foundation, MOT/fee activation gates.

---

## 3. Shared concepts (without merging incompatible lifecycles)

| Concept | Student | Expense | Faculty |
| --- | --- | --- | --- |
| Approved obligation | Agreed fee / schedule context | APPROVED Expense | APPROVED Entitlement |
| Valid settlement | POSTED Payment | POSTED ExpensePayment | POSTED FacultyCompensationPayout |
| Reversal | Payment REVERSED | ExpensePayment REVERSED | Payout REVERSED |
| Current outstanding | Fee receivables | Vendor / reimb payables | FC payables |
| Centre | **Not on Payment** | centre FK + snapshots | centre FK + snapshots |

Do not merge status enums across domains.

---

## 4. Reporting date foundations

| Date | Use |
| --- | --- |
| Admission date | Eligibility / portfolio context — not collection activity |
| Fee agreement / change approval | Receivable basis |
| Student `payment_date` | Gross / valid collection activity |
| Student `created_at` | Audit only |
| Student `reversed_at` IST date | Reversal adjustments |
| Expense `expense_date` / invoice date | Obligation context |
| Expense `approved_at` | Approved activity |
| ExpensePayment `payment_date` | Payment activity |
| ExpensePayment `reversed_at` IST | Expense reversal adjustments |
| Entitlement `approved_at` | FC approved activity |
| Payout `payment_date` | FC payout activity |
| Payout `reversed_at` IST | FC reversal adjustments |
| Recurring occurrence due date | Planning / action counts only |
| Current as-of | IST business date for all Family B metrics |

Use timezone-aware datetime boundaries for timestamp→date conversion.

### Periods

Today; This Week (Monday start unless prior architecture overrides); This Month (**default**); Last Month; Financial Year; Custom Date Range.  
Current-period activity ends at current business date. Historical periods use inclusive approved boundaries. Current balances always labelled **current**, never as historical period-end.

---

## 5. Gross / reversal / net movement

For each domain:

1. **Gross original** — original `payment_date` in period (includes rows later reversed).  
2. **Reversal adjustments** — `reversed_at` IST date in period.  
3. **Net adjusted** — Gross − Reversal adjustments for the selected period.  

Cross-period: November recording + December reverse → November gross includes amount; November valid excludes after reverse; December shows reversal adjustment; do **not** subtract the same adjustment from November net and December again incorrectly. Valid POSTED excludes reversed rows always.

Reversal ≠ actual cash refund/recovery.

---

## 6. Retrospective expense recognition (EX07 / P018)

States to distinguish: claimed org-paid; pending approval; approved awaiting recognition; recognized historical payment; rejected; reversed recognition.  
Use authoritative actual payment date where accepted. Recognition recording date is **not** a second cash outflow. Already-paid org expenses are not ordinary new vendor payables. Keep exception visibility (UF-EXP-RETRO).

---

## 7. Employee reimbursement

Distinguish employee-funded expense, approved reimbursement obligation, valid reimbursement settlement, outstanding reimbursement payable.  
Personal spend is not org cash before reimbursement settlement. Never count same expense as both vendor and reimbursement payable.

---

## 8. Recurring expense

Templates / ungenerated occurrences = planning (Family E). Generated `Expense` enters approval/payment workflows. Never double-count occurrence + linked Expense.

---

## 9. Unified receivables and payables

**Receivables:** accepted student fee outstanding only. Preserve valid payment deductions, fee-change approvals, payment reversals, cancellation, schedule review, unscheduled, confirmed overdue definitions. Full outstanding ≠ overdue. No new receivable sources without rules.

**Payables:** Vendor + Employee reimbursement + Faculty compensation payables. Exclude pending approvals, retro pending, ungenerated recurring, rejected/cancelled.

**Receivable–Payable difference:** optional; prefer deferral if misleading; never call working capital/liquidity/profit.

---

## 10. Mandatory synthetic reconciliation (architecture expectations)

Assumptions: compatible reporting scopes; eligible approved populations; identical activity periods; no retro exceptions; INR; EX20 intact.

| Item | Amount (₹) |
| --- | --- |
| Student agreed fees | 5,00,000 |
| Valid student collections | 3,50,000 |
| Current student receivables | 1,50,000 |
| Approved ordinary expense obligations | 1,15,000 |
| Valid ordinary expense payments | 85,000 |
| Current vendor payables | 25,000 |
| Current employee reimbursement payables | 5,000 |
| Approved faculty compensation | 1,25,000 |
| Valid faculty payouts | 92,500 |
| Current faculty payables | 32,500 |
| **Total valid recorded outflows** | **1,77,500** |
| **Recorded collection–outflow difference** | **1,72,500** |
| **Total current payables** | **62,500** |

### Reversal scenario

Reverse student ₹10,000; expense ₹5,000; faculty ₹7,500 (eligible outstanding restored).

| Item | Expected (₹) |
| --- | --- |
| Valid student collections | 3,40,000 |
| Current student receivables | 1,60,000 |
| Valid ordinary expense payments | 80,000 |
| Ordinary expense current payables | 35,000 |
| Valid faculty payouts | 85,000 |
| Current faculty payables | 40,000 |
| Total valid recorded outflows | 1,65,000 |
| Collection–outflow difference | 1,75,000 |
| Total current payables | 75,000 |

Reversal adjustments reported separately; not cash recovery.

### Cross-period reversal

Payment/expense/faculty recorded November, reversed December → verify November gross, November valid after reverse, December reverse adj., December net, current receivables/payables; prevent double subtraction.

---

## 11. EX20 double-counting prevention

| Money event | Authoritative model |
| --- | --- |
| Student collection | `Payment` |
| Ordinary expense settlement | `ExpensePayment` |
| Faculty settlement | `FacultyCompensationPayout` |

Official Receipt ≠ additional collection. Recurring occurrence ≠ payment. Entitlement ≠ payout. Approval history ≠ obligation.  
Aggregate per domain then compose; use grouped subqueries / stable IDs — **not** `SUM(DISTINCT amount)`.

---

## 12. Database / ORM policy

P020-A: **no migrations**. Prefer read-only query services over stored balances. Future Centre attribution for student finance requires separate authorization — no silent backfill.  
Performance: reuse P019-B6/BA measurement discipline; populations 0/10/100/500/1000; bound query growth; no N+1; Decimal accuracy; PostgreSQL EXPLAIN required before production claims. SQLite tests do not prove PG readiness. Neon access forbidden in this phase.

---

## 13. Service architecture (future)

Proposed: `apps/finance/unified_financial_reporting.py` (read-only). Resolve auth → date context → metric availability → domain aggregates → scope compatibility → reconcile → structured result + drill-down metadata + unavailable/anomaly states. Reuse existing helpers; do not duplicate formulas. **Not implemented in P020-A.**

---

## 14. Production safety

Preserve base defaults: ISSUANCE False; EXTERNAL False; VOID True; SYNTHETIC False. Isolated tests may override VOID False / SYNTHETIC True. Do not modify `.env`, activate fee schedules, live MOT, or deploy.
