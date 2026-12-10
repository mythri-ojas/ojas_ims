# P022 UAT Scope and Acceptance Criteria

**Phase:** P022-A  
**Baseline:** P021-BA `2b36e319fef81d0269c3616b28a28a61c4d459c3` · schema `finance.0023` / `accounts.0002`  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Roadmap](P022_UAT_EXECUTION_ROADMAP.md) · [Sign-off](P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. In scope (Release 1 business UAT)

UAT validates **already accepted** Django behavior against approved specifications and decisions (C1–C111). Scope is limited to modules delivered through P021:

| Domain | In-scope behavior (examples) | Primary sources |
| --- | --- | --- |
| Auth / session | Login, logout, password change, throttle/inactive | P021-B1; C17; C99–C100 |
| Dashboard | Enquiry KPIs; unified finance tiles (available metrics) | Dashboard + UF dashboard specs |
| Enquiry | Create, list, follow-up, status transitions | Enquiry specs; C19–C21 |
| Course / Faculty master | CRUD/active flags per accepted masters | C22–C23 |
| Batch | Lifecycle, capacity constraints | C24 |
| Admission | Enrolment, agreed fee, capacity | C25 |
| Payments | Record, reverse (approved), fee-change gates | Finance payment spec; C26–C30 |
| Receipts | Synthetic issuance path only; void/reprint where gated | Payment receipt spec; C31–C32 |
| Fee dues / follow-up | Dues, aging, follow-up, promises, closure | Fee dues/follow-up specs; C33–C48 |
| Expenses / recurring | Draft→approve→pay→reverse; generate occurrences | Expense/recurring specs; C49–C67 |
| Faculty compensation | Agreements, entitlements, payouts, reverse | Faculty compensation specs; C68–C81 |
| Unified finance | Activity, balances, centre slice, reports (non-deferred) | UF specs; C82–C96 |
| Centre foundation | Membership, revoke, isolation | Centre specs; C52–C54; P021-B3 |
| Security negative | Unauthorized URLs, CSRF, denied downloads | P021 SR/FS/AP catalogues |

---

## 2. Out of scope / deferred (not defects)

See Master Plan §6. Highlights:

| Topic | Treatment |
| --- | --- |
| MFA / SSO | DEFERRED — exclude |
| UF-DIFF-RP, historical as-of where deferred | DEFERRED — exclude |
| Exports, payroll, GL, P&L | DEFERRED — exclude |
| Live MOT / external register | BLOCKED by PB-08 — not UAT “feature fail” |
| Operational schedule ACTIVE activation | Fail-closed by design — not a defect |
| Student Centre backfill | DEFERRED — FI17 unavailable ≠ zero |
| Neon / production deploy | **NOT AUTHORIZED** |

---

## 3. Acceptance criteria by phase

### P022-A (this phase)

| Criterion | Pass condition | Status |
| --- | --- | --- |
| Planning docs complete | Nine P022 UAT docs + verification index | In progress via this pack |
| Controls package | UA01–UA30 documented (D-P022-01) | Documented |
| Environment architecture | D-P022-02 described; settings/safety/commands present | Documented / implemented |
| Defect + sign-off policies | D-P022-03 / D-P022-04 documented | Documented |
| Environment smoke | Isolation refuse + seed/reset round-trip evidence placeholders | **PLACEHOLDER — not business UAT** |
| Business scenarios | N/A for A | **NOT EXECUTED** |
| C112 | Formal P022-A acceptance | **PENDING** |

### P022-B1…B5 (future)

| Criterion | Pass condition |
| --- | --- |
| Scenario execution | Planned scenarios for the phase executed and recorded |
| Critical/High defects | Zero open blocking defects for the phase scope |
| Financial reconciliation | Module totals match reconciliation spec where applicable |
| Role coverage | Allowed and denied roles exercised per matrix |
| Evidence | Pack under `docs/verification/p022-b*/` |

### P022-BA (future)

| Criterion | Pass condition |
| --- | --- |
| Consolidated results | All in-scope prefixes reconciled |
| Business sign-off | Template completed and signed (D-P022-04) |
| PB-09 | Cleared only after business sign-off |
| Production | Still requires separate authorization (PB-10) and infra PB clearance |

---

## 4. Scenario result vocabulary

| Result | Meaning |
| --- | --- |
| **NOT EXECUTED** | Planned but not run (default for P022-A business scenarios) |
| **PASS** | Observed behavior matches accepted requirement |
| **FAIL** | Deviation from accepted requirement (file defect) |
| **BLOCKED** | Cannot run due to environment/dependency/open blocker |
| **DEFERRED** | Intentionally out of R1 UAT (exclusion list) |

No business scenario may be marked **PASS** during P022-A.

---

## 5. Planned counts vs acceptance

| Prefix | Planned | Acceptance note |
| --- | ---: | --- |
| UAT-AUTH | 25 | Must cover success + denied + inactive |
| UAT-DASH | 20 | Unavailable metrics must not display as zero |
| UAT-ENQ | 30 | Converted ≠ admission until admission created |
| UAT-COURSE | 15 | Inactive course excluded from new enrolment paths |
| UAT-FAC | 20 | Master only; payouts under UAT-FCOMP |
| UAT-BATCH | 25 | Capacity and status gates |
| UAT-ADM | 30 | Agreed fee server-side; capacity |
| UAT-PAY | 40 | Decimal money; reverse audit |
| UAT-RCT | 25 | Synthetic only; operational MOT blocked |
| UAT-DUES | 55 | Include fail-closed activation cases as expected |
| UAT-FUP | 45 | Promise/closure rules |
| UAT-EXP | 50 | Draft→approve→pay→reverse |
| UAT-REC | 25 | Generate only; no auto-pay |
| UAT-FCOMP | 45 | Entitlement≠payout until posted |
| UAT-UFIN | 50 | Exclude UF-DIFF-RP |
| UAT-CENTRE | 30 | Multi-centre + revoked |
| UAT-UX | 20 | Document viewports |
| UAT-E2E | 15 | Happy-path journeys only where fixtures support |
| **Total** | **565** | |

---

## 6. Traceability rules

1. Prefer domain requirement IDs (`FD-*`, `EX*`, `FI*`, `SR*`…) as primary rows.  
2. Map acceptance anchors `C##` in an “Accepted under” column — do not duplicate every C as a scenario.  
3. Disambiguate colliding IDs with namespaces (e.g. fee `FD-01` vs faculty dashboard `FD01`; fee follow-up `FC01–FC05` vs faculty compensation `FC01–FC22`; security `SR01–SR40` vs fee-edit `SR01–SR04`).  
4. Sources: module specs, `docs/P020_REQUIREMENTS_TRACEABILITY_MATRIX.md`, expense/security matrices, `docs/DECISION_LOG.md`.

---

## 7. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**
