# Unified Finance Implementation Plan (P020-A / C82)

**Status:** P020-A…B6/B6A accepted (C82–C95). Do not start P020-BA until separately authorized.
Reconciled with `docs/DEVELOPMENT_ROADMAP.md`.

---

## Phase overview

| Phase | Objective | Migrations | App code |
| --- | --- | --- | --- |
| **P020-A** | Architecture, metrics, Centre matrix, security, acceptance matrix | None | Docs only — **ACCEPTED** |
| **P020-B1** | Unified metric & reporting service foundation | None (`finance.0022`) | **ACCEPTED C84–C85** |
| **P020-B2** | Collections, ordinary expense, faculty payout & reversal integration | None (`finance.0022`) | **ACCEPTED C86–C87** — `unified_financial_activity.py` |
| **P020-B3** | Consolidated current receivables & payables | Prefer none | Balance metrics + payable composition |
| **P020-B4** | Centre-wise reporting & scope compatibility | Prefer none unless separately authorized attribution | Matrix enforcement + unavailable states |
| **P020-B5** | Executive dashboard & financial action centre | Prefer none | Dashboard strip + action tiles |
| **P020-B6** | Consolidated financial reports & exact drill-downs | Prefer none | Report pages + drill-down contract |
| **P020-BA** | Final consolidated acceptance | Freeze check | Evidence pack + regression |

---

## P020-A (complete when gates pass)

- **Objective:** Unified financial integration architecture and business rules.  
- **Dependencies:** P019-BA / C81.  
- **Scope:** Docs listed in authorization; FI01–FI25; ≥60 architecture scenarios; regression freeze.  
- **Exclusions:** All implementation; migrations; UI; permission grants; Neon; deploy.  
- **Acceptance:** Architecture gates in verification pack.  
- **Checkpoint:** `docs(finance): define unified financial integration architecture`

---

## P020-B1 — Unified Financial Metric and Reporting Service Foundation

| Item | Definition |
| --- | --- |
| Objective | Read-only service scaffolding: auth context, date context, availability, structured results |
| Dependencies | P020-A accepted |
| Exact scope | `apps/finance/unified_financial_reporting.py` (+ thin helpers); isolated tests for unavailable/zero distinction; period resolver FY/IST |
| Exclusions | Dashboard UI; composed UF-DIFF-CO unless stubs; schema; permission expansion; historical as-of |
| Models | None new |
| Migration policy | No migrations preferred |
| Business rules | FI13–FI20, FI23 |
| Acceptance | Service returns typed metric envelopes; unauthorized → unavailable; Decimal; no writes |
| Security | Reuse existing helpers; GET-only consumers later |
| Reconciliation | N/A beyond stub envelopes |
| ORM | Query count smoke on empty DB |
| Browser | Optional N/A |
| Regression | Full pytest |
| Docs | Update status; B1 evidence |
| Checkpoint | Local commit after acceptance |

---

## P020-B2 — Collections, Ordinary Expense, Faculty Payout and Reversal Integration

| Item | Definition |
| --- | --- |
| Objective | Wire UF-STU-*, UF-EXP-VALID/GROSS/REV/NET, UF-FC-VALID/GROSS/REV/NET, UF-OUT-VALID via existing helpers |
| Dependencies | B1 |
| Exact scope | Period activity + reversal adjustments; EX20 separation tests; synthetic reconciliation amounts |
| Exclusions | Current balances (B3); dashboard (B5); student Centre backfill |
| Migration policy | None |
| Business rules | FI01–FI06, FI10, FI21–FI22 |
| Acceptance | Synthetic ₹ reconciliation scenarios; cross-period reversal; no double subtract |
| Security | Module permission gating per component |
| ORM / PG | Aggregation EXPLAIN notes; no Neon |
| Checkpoint | Local after gates |

---

## P020-B3 — Consolidated Current Receivables and Payables

| Item | Definition |
| --- | --- |
| Objective | UF-STU-RECV; vendor/reimb/FC payables; UF-PAY-TOTAL; retro/pending excluded correctly |
| Dependencies | B2 |
| Exclusions | UF-DIFF-RP unless explicitly enabled with labels; historical as-of |
| Business rules | FI05, FI07–FI11 |
| Acceptance | Payable composition; receivable rules from P015–P017 preserved |
| Checkpoint | Local after gates |

---

## P020-B4 — Centre-Wise Financial Reporting and Scope Compatibility

| Item | Definition |
| --- | --- |
| Objective | Enforce Centre matrix; suppress incompatible combined totals; All authorized Centres behavior |
| Dependencies | B3 |
| Exclusions | Student Centre attribution migration unless separately authorized |
| Business rules | FI16–FI18 |
| Acceptance | Cross-Centre security scenarios CTR*; scoped user never sees fabricated student Centre totals |
| Checkpoint | Local after gates |

---

## P020-B5 — Executive Dashboard and Financial Action Centre

| Item | Definition |
| --- | --- |
| Status | **ACCEPTED (C92–C93)** |
| Objective | Financial Overview section + action tiles; trends; preserve existing strips |
| Dependencies | B4 |
| Module | `apps/finance/unified_financial_dashboard.py` |
| Exclusions | Unrelated ops redesign; profit terminology; nav proliferation without need; B6 report pages |
| Acceptance | Matrix 200; E2E A–Y; browser 112; unauthorized tiles hidden; labels for period vs current |
| Performance | TruncMonth trends; ORG_WIDE comparison gated; ORM budgets updated |
| Checkpoint | Local after gates; evidence `docs/verification/p020-b5/` + `p020-b5a/` |

---

## P020-B6 — Consolidated Financial Reports and Exact Drill-Downs

| Item | Definition |
| --- | --- |
| Status | **ACCEPTED (C94–C95)** |
| Objective | Report surfaces + FI19 drill-down contract; pagination ≠ total |
| Dependencies | B5 |
| Module | `apps/finance/unified_financial_reports.py` |
| Exclusions | CSV/Excel/PDF; GL exports; UF-DIFF-RP; historical as-of |
| Acceptance | Matrix 220; E2E A–Y; browser 126; exact drill-downs |
| Checkpoint | Local after gates; evidence `docs/verification/p020-b6/` + `p020-b6a/` |

---

## P020-BA — Final Consolidated Acceptance

| Item | Definition |
| --- | --- |
| Status | **ACCEPTED (C96)** |
| Objective | Full regression, security checklist, migration freeze, evidence pack, decision close |
| Dependencies | B6 |
| Exclusions | Production deploy; Neon; fee/MOT activation; P021 implementation |
| Acceptance | Matrix 400; E2E A–AH; browser 196; all P020 gates; production blockers listed |
| Checkpoint | Local acceptance commit; evidence `docs/verification/p020-ba/` + final reports |

---

## Global exclusions (all P020 phases unless re-authorized)

New transaction models; GL/ERP; bank balances; net profit; payroll/tax; historical as-of reconstruction; production push/merge/deploy; `.env` / Neon; operational fee ACTIVE; live MOT issuance.
