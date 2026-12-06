# Unified Finance Architecture (P020-A / C82)

**Status:** Architecture accepted. No application code in P020-A.  
**Baseline:** P019-BA · C81 · `finance.0022`.

---

## 1. Architectural intent

Provide a **read-only orchestration layer** over three accepted financial domains so management can see collections, ordinary outflows, faculty outflows, receivables, and payables with consistent date bases, Centre authorization, and reconciliation — without inventing a ledger or replacing transaction services (FI23).

```
Authorization + Centre scope (FI16)
        ↓
Date / period context (FI14–FI15)
        ↓
Domain helpers (student | expense | faculty)  ← existing authoritative formulas
        ↓
Scope compatibility matrix (FI17–FI18)
        ↓
Unified metric results + drill-down metadata + unavailable/anomaly
```

---

## 2. Existing finance architecture assessment

| Area | Assessment |
| --- | --- |
| Student Payment / reverse / receipt | Mature; Payment authoritative; Receipt documentary; `batch_at_payment` nullable |
| Fee schedule / installment / allocation / dues | Mature; portfolio buckets defined; ACTIVE schedule activation blocked in prod |
| Fee follow-ups | Operational actions; not cash |
| Expense + ExpensePayment + recurring | Centre-scoped; metric dictionary accepted; EX20 enforced |
| Faculty agreement / entitlement / payout | Centre-scoped; EX20; historical as-of deferred |
| Dashboard | Separate strips for collections, dues, expense, faculty — do not silently merge money engines |
| Shared concept | POSTED settlement + separate REVERSED adjustment + current outstanding stock |

Incompatible lifecycles must remain separate enums and tables.

---

## 3. Metric family separation

Period activity (A), current balances (B), approval workflow (C), reversal adjustments (D), planning estimates (E), action counts (F), unavailable/anomaly (G) must not be blended without an explicit dictionary entry.

---

## 4. Centre and legacy student limitation (mandatory)

Expense and Faculty Compensation carry `centre` FK + snapshots.  
`Payment` has **no** Centre FK; only optional `batch_at_payment`.  

**FI17:** Do not assign Centre from current Batch/Faculty/Course without an approved historical attribution contract. Do not backfill. Do not expose global student totals to Centre-scoped users via a combined report. Combined metrics that require comparable Centre populations become **unavailable** for scoped users when student finance cannot be Centre-filtered reliably.

Director/Admin org-wide roles may see institute-level combined metrics when module permissions allow, still without inventing per-Centre student ownership.

---

## 5. Unified reporting service (proposed — B1+)

Module: `apps/finance/unified_financial_reporting.py` — **P020-B1 (C84–C85)** foundation.  
Activity: `apps/finance/unified_financial_activity.py` — **P020-B2 (C86–C87)** gross/valid/rev/net + combined UF-OUT-VALID/UF-DIFF-CO/UF-DIFF-NET.
Balances: `apps/finance/unified_financial_balances.py` — **P020-B3 (C88–C89)** current receivables/payables + UF-PAY-TOTAL; UF-DIFF-RP deferred.
Centres: `apps/finance/unified_financial_centres.py` — **P020-B4 (C90–C91)** Centre comparison + FI17 Centre-sliced student unavailable.

Responsibilities:

1. Resolve user role + Centre membership (revalidate per request).  
2. Resolve period / as-of context.  
3. Determine metric availability from permission + scope matrix.  
4. Call existing domain aggregates (no formula forks).  
5. Validate compatibility for composed metrics (UF-OUT-VALID, UF-DIFF-CO, UF-PAY-TOTAL).  
6. Return structured DTOs with totals, counts, drill-down filters, availability flags.  

No writes. No new transaction types. See `UNIFIED_FINANCE_FOUNDATION_SPECIFICATION.md`.

---

## 6. Drill-down contract

Every published metric carries:

| Field | Meaning |
| --- | --- |
| `metric_id` | Dictionary ID |
| `date_basis` | payment_date / reversed_at / approved_at / current as-of |
| `date_range` / `as_of` | Period or current |
| `centre_scope` | Org-wide / membership set / unavailable |
| `domain` | student / expense / faculty / unified |
| `lifecycle_states` | e.g. POSTED |
| `destination` | Authoritative report URL name |
| `population_count` | Exact eligible count |
| `monetary_total` | Decimal or null if unavailable |

Paginated page subtotals ≠ report total (FI19).

---

## 7. Integrity and anomaly handling

Fail closed for unreliable totals. Surface negative outstanding / overpaid / invalid lifecycle / missing attribution / orphan refs / inconsistent reversal metadata / duplicate joins / unreconciled aggregates / unauthorized sources. Do not silent clamp. Do not auto-repair history.

---

## 8. ORM / performance

Reuse P019-BA dashboard measurement discipline (do not assume obsolete B4 count “85”). Future measure: unified overview, domain helpers, receivables, payables, monthly trends, Centre filter, action centre, full dashboard at N∈{0,10,100,500,1000}. Bounded growth; no N+1; Decimal; PostgreSQL EXPLAIN before production claims. Existing PG concurrency blockers remain pending — document, do not access Neon.

---

## 9. UI architecture (future — not P020-A)

Preserve Mythri Ojas logo, navy/teal, Inter + Plus Jakarta Sans, Bootstrap 5.3, icons, responsive shell, tokens. Propose compact KPI cards, explicit date/as-of/scope labels, accessible charts, Indian currency formatting, empty/unavailable/restricted states. No new frontend dependencies without justification.

---

## 10. Navigation (recommendation)

**P020-B5 ACCEPTED (C92–C93):** Operations Dashboard hosts Unified Financial Overview + Financial Action Centre via `unified_financial_dashboard.py`.

**P020-B6 ACCEPTED (C94–C95):** Finance Reports sidebar workspace (`unified_financial_reports.py`) with exact dashboard drill-downs. Separate domain tabs for combined outflows/reversals.

**P020-BA ACCEPTED (C96):** Final consolidated development acceptance complete. **P020 COMPLETE** for R1 development. **P021** is next (security review). Production deployment **NOT AUTHORIZED**.
