# Unified Finance Dashboard Specification (P020-A / C82)

**Status:** Architecture only. **No UI implementation in P020-A.**  
**Preserve:** Existing Operations Dashboard sections and money engines.

---

## 1. Existing sections to preserve

1. Primary operational KPIs  
2. Latest Admissions  
3. Course-wise Enquiries  
4. Existing Action Centre  
5. Batch-wise student collections  
6. Fee Dues Overview  
7. Expense Overview  
8. Faculty Compensation Overview  

Do not redesign unrelated operational modules. Do not silently merge Faculty into Expense.

---

## 2. Proposed hierarchy

```
Operations Dashboard
├── Operational strip (unchanged)
├── Financial Overview (new — P020-B5)
│   ├── Period activity (labelled month / selected period)
│   ├── Current balances (labelled as-of IST)
│   ├── Compatibility / unavailable banners
│   └── Links to domain reports
├── Domain strips (existing; avoid duplicate identical totals without purpose)
│   ├── Collections / Fee Dues
│   ├── Expense Overview
│   └── Faculty Compensation Overview
└── Management Action Centre (consolidated authorized counts — B5)
```

Avoid repeating the same financial total in Financial Overview and domain strips without a clear purpose (overview = cross-domain; strip = domain detail).

---

## 3. Recommended Financial Overview metrics

**Period activity (default This Month):**

- Valid student collections (UF-STU-VALID)  
- Valid ordinary expense payments (UF-EXP-VALID)  
- Valid faculty payouts (UF-FC-VALID)  
- Total valid recorded outflows (UF-OUT-VALID) — if compatible  
- Recorded collection–outflow difference (UF-DIFF-CO) — if compatible; **not profit**  
- Reversal adjustments (domain D metrics) where useful  

**Current balances (as-of IST today):**

- Current student fee receivables (UF-STU-RECV)  
- Current vendor payables (UF-EXP-VENDOR)  
- Current employee reimbursement payables (UF-EXP-REIMB)  
- Current faculty compensation payables (UF-FC-PAY)  
- Total current payables (UF-PAY-TOTAL) — if compatible  

**Exceptions / pipeline (not obligations):**

- Pending financial approvals (expense + FC pending; separate counts)  
- Retrospective recognition exceptions  

Combined metrics require compatible authorization scope; otherwise show **Unavailable** with reason, never zero.

---

## 4. Trends (B5+)

Six-month and FY activity series:

- Student collections  
- Ordinary expense payments  
- Faculty payouts  
- Total valid recorded outflows (where compatible)  
- Reversal adjustments (optional secondary)

Exact approved date bases; include zero-activity periods. **No** historical outstanding trends without reconstruction (FI12).

---

## 5. Management Action Centre

Authorized counts only — **never** sum heterogeneous units into one total:

| Action | Destination |
| --- | --- |
| Student fee follow-ups due | Follow-up register |
| Confirmed overdue fee admissions | Fee dues overdue |
| Fee schedule review required | Review list |
| Pending fee follow-up closure requests | Closure queue |
| Pending reopened fee follow-up reviews | Reopen review |
| Pending expense approvals | Expense pending |
| Current vendor payable expenses | Vendor unpaid |
| Current employee reimbursement payables | Reimb unpaid |
| Retrospective recognition pending | Retro filter |
| Recurring expenses due/overdue | Recurring register |
| Pending faculty entitlement approvals | FC pending |
| Unpaid faculty entitlements | FC unpaid |
| Partially paid faculty entitlements | FC partial |

Hide tiles the user cannot access.

---

## 6. Navigation recommendation

Simplest consistent approach: keep Dashboard as home; deep-link to existing Expense / Faculty / Fee Dues reports. Add a dedicated Finance Overview sidebar entry **only if** B5/B6 density justifies it. Do not add links to unimplemented features. **No navigation changes in P020-A.**

---

## 7. UI tokens / a11y (future)

Preserve official logo, navy/teal, Inter body, Plus Jakarta Sans headings, Bootstrap 5.3, Bootstrap Icons, responsive shell, design tokens. Compact KPI cards; explicit period / as-of / scope labels; accessible charts; Indian currency formatting; meaningful empty / unavailable / restricted states. No new external frontend dependencies without justification.
