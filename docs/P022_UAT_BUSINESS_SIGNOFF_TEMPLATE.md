# P022 UAT Business Sign-off Template

**Phase:** Template authorized under **D-P022-04** (sign-off policy); execution belongs to **P022-BA**  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Scope](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md) · [Defect Process](P022_UAT_DEFECT_MANAGEMENT_PROCESS.md)  
**Current programme status:** **BUSINESS UAT NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Sign-off policy (D-P022-04)

1. Only the completed template below constitutes business acceptance for isolated UAT.  
2. Unsigned, partial, or “email OK” without this form does **not** clear PB-09.  
3. Sign-off accepts **isolated synthetic UAT** results for Release 1 in-scope behavior.  
4. Sign-off does **not** authorize production deploy, Neon cutover, live MOT, or schedule activation.  
5. Deferred exclusions remain out of scope even after sign-off.  
6. Open Critical/High in-scope defects: **sign-off forbidden**.  
7. Infra blockers PB-01…PB-08, PB-10, PB-11 may remain OPEN; they block go-live, not necessarily isolated UAT acceptance — record them explicitly.

**This template must not be marked signed during P022-A.**

---

## 2. Document control

| Field | Value |
| --- | --- |
| Product | OjasIMS Release 1 |
| UAT programme | P022 |
| Environment | Isolated `config.settings.uat` / `.uat/` |
| Baseline HEAD at sign-off | _TBD at BA_ |
| Schema | _Expect finance.0023 / accounts.0002 unless additive fix noted_ |
| Evidence packs | `docs/verification/p022-*/` |
| Sign-off date | _TBD_ |

---

## 3. Scope confirmation

| Item | Confirmed (Y/N) |
| --- | --- |
| In-scope modules per Scope & Acceptance Criteria | _ |
| Deferred list understood (MFA/SSO, UF-DIFF-RP, exports, payroll/GL/P&L, live MOT, etc.) | _ |
| Synthetic fees not treated as operational pricing | _ |
| Production not authorized by this sign-off | _ |

---

## 4. Execution summary (fill at BA)

| Prefix | Planned | Executed | PASS | FAIL | BLOCKED | DEFERRED | NOT EXECUTED |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UAT-AUTH | 25 | | | | | | |
| UAT-DASH | 20 | | | | | | |
| UAT-ENQ | 30 | | | | | | |
| UAT-COURSE | 15 | | | | | | |
| UAT-FAC | 20 | | | | | | |
| UAT-BATCH | 25 | | | | | | |
| UAT-ADM | 30 | | | | | | |
| UAT-PAY | 40 | | | | | | |
| UAT-RCT | 25 | | | | | | |
| UAT-DUES | 55 | | | | | | |
| UAT-FUP | 45 | | | | | | |
| UAT-EXP | 50 | | | | | | |
| UAT-REC | 25 | | | | | | |
| UAT-FCOMP | 45 | | | | | | |
| UAT-UFIN | 50 | | | | | | |
| UAT-CENTRE | 30 | | | | | | |
| UAT-UX | 20 | | | | | | |
| UAT-E2E | 15 | | | | | | |
| **Total** | **565** | | | | | | |

---

## 5. Defect disposition at sign-off

| Severity | Open | Waived (attach note) | Closed |
| --- | ---: | ---: | ---: |
| Critical | _must be 0_ | _not allowed_ | |
| High | _must be 0_ (money/security) | | |
| Medium | | | |
| Low | | | |

---

## 6. Financial reconciliation acknowledgment

| Check | Result |
| --- | --- |
| Student collections vs posted payments (sample set) | _ |
| Expense payments / reversals sample | _ |
| Faculty payouts sample | _ |
| Unified finance available metrics ≠ false zeros | _ |
| Spec used | `docs/P022_UAT_FINANCIAL_RECONCILIATION_SPECIFICATION.md` |

---

## 7. Production blocker acknowledgment

| ID | Status at sign-off | Blocks go-live? |
| --- | --- | --- |
| PB-01 … PB-08 | OPEN / note | Yes |
| PB-09 | Cleared by this sign-off when signed | Yes until signed |
| PB-10 | OPEN until explicit deploy auth | Yes |
| PB-11 | OPEN / soft | Soft |

---

## 8. Approval block (do not complete in P022-A)

| Role | Name | Signature | Date |
| --- | --- | --- | --- |
| Business UAT Lead | | | |
| Module owners (attach list) | | | |
| Engineering representative | | | |
| Director (business acceptance) | | | |

### Declarations (Director)

- [ ] I accept isolated UAT results for in-scope Release 1 behavior.  
- [ ] I understand deferred features are excluded.  
- [ ] I understand **PRODUCTION REMAINS NOT AUTHORIZED** until separate written authorization and infra clearance.  
- [ ] I understand live MOT and operational schedule activation remain blocked.

**P022-A status:** template published only — **NOT SIGNED**.

---

## 9. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**
