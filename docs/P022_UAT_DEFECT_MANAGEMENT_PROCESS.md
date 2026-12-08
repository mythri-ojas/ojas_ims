# P022 UAT Defect Management Process

**Phase:** P022-A · Decision package **D-P022-03** (defect severity)  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Scope](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md) · [Sign-off](P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Purpose

Define how deviations found during isolated UAT are classified, triaged, fixed, and retested — without treating deferred R1 exclusions or production infra blockers as ordinary product defects.

---

## 2. Defect record minimum fields

| Field | Content |
| --- | --- |
| ID | `UAT-DEF-###` (sequential per programme) |
| Scenario ID | e.g. `UAT-PAY-012` |
| Requirement / decision | Domain ID and/or `C##` |
| Module | Auth, Enquiry, Finance, … |
| Severity | Critical / High / Medium / Low (below) |
| Environment | `config.settings.uat` + HEAD SHA |
| Steps | Repro on synthetic data |
| Expected | Per accepted spec |
| Actual | Observed |
| Evidence | Screenshot/path under `docs/verification/p022-*/` |
| Status | New / Triaged / In fix / Retest / Closed / Rejected / Deferred-exclusion |

Do not paste secrets, full production-like PII, or `.env` values into defect records.

---

## 3. Severity taxonomy (D-P022-03)

| Severity | Definition | Examples | Phase exit |
| --- | --- | --- | --- |
| **Critical** | Financial integrity break, unauthorized money/file access, data loss, auth bypass | Wrong posted total; cross-centre payment visibility; CSRF-less state change accepted | **Blocks** phase and BA sign-off |
| **High** | Major workflow failure for in-scope happy path; incorrect dues/outstanding; permission hole for sensitive read | Cannot record payment as Finance; dues show zero when outstanding exists | **Blocks** module/phase exit |
| **Medium** | Incorrect non-money labeling, confusing navigation, partial filter bug with workaround | Wrong badge text; filter omits edge status | Must be dispositioned before BA; may waive with Director note |
| **Low** | Cosmetic / copy / minor responsive polish | Spacing; icon alignment | Track; not phase-blocking |

---

## 4. What is **not** a UAT defect

| Observation | Classification |
| --- | --- |
| MFA / SSO absent | Deferred exclusion |
| UF-DIFF-RP unavailable | Deferred exclusion |
| Export buttons absent | Deferred exclusion |
| Live MOT blocked with issuance false | Expected safety gate |
| Operational schedule activation refused | Expected fail-closed |
| Neon concurrency (F-PG-01) | Infra **PB-01** — not app UAT defect |
| Durable prod storage missing | Infra **PB-02** |
| Deployed HSTS/logging/backups | Infra **PB-03…PB-07**, **PB-11** |
| Synthetic fee ≠ marketing brochure | Expected (non-operational pricing) |

Record exclusions as **DEFERRED** / **BLOCKED (infra)** on the scenario sheet, not as FAIL against product scope.

---

## 5. Triage workflow

```text
Executor logs defect
    → Business Lead + Engineering triage (severity + in/out of scope)
        → In scope: Engineering fix on feature branch (additive migrations only if authorized)
        → Out of scope / deferred: mark Rejected or Deferred-exclusion
        → Infra blocker: link PB-##; scenario BLOCKED
    → Retest on disposable UAT after re-seed if data tainted
    → Close only when scenario PASS on retest
```

Rules:

1. Fixes must not expand permissions beyond approved matrices.  
2. Fixes must not enable live MOT or operational schedule activation.  
3. Do not “fix” UAT by pointing at Neon.  
4. Critical/High money bugs require reconciliation recheck ([Financial Reconciliation Spec](P022_UAT_FINANCIAL_RECONCILIATION_SPECIFICATION.md)).

---

## 6. Stop / continue rules (UA21–UA22)

| Condition | Action |
| --- | --- |
| Open Critical in current phase scope | Stop phase exit; fix/retest |
| Open High in current phase scope | Stop phase exit unless Director explicitly waives in writing (rare; money/security High not waivable) |
| Medium/Low only | Continue execution; disposition before BA |
| Isolation guard failure | Stop all seed/UAT; treat as Critical process issue |

---

## 7. Linkage to production blockers

| Blocker | UAT handling |
| --- | --- |
| PB-01…PB-08, PB-10, PB-11 | Remain OPEN; document as go-live blockers; do not fail business UAT for their absence |
| PB-09 | Cleared only after business sign-off (P022-BA) |

---

## 8. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**
