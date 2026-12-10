# P022-B3 Scenario Execution Matrix

**Phase:** P022-B3 / B3A — Expenses, recurring expenses and faculty compensation UAT
**Baseline HEAD:** `100be4b1500a84b49718ddefc77356f2f1371f14`
**B2 acceptance:** `d15408951977dceac18fb40952c3c6176e6acb5f`
**B2A evidence checkpoint:** `100be4b1500a84b49718ddefc77356f2f1371f14`
**Authoritative B3 set:** EXP 50 + REC 25 + FCOMP 45 = **120**
**Letter overlays:** UAT-E2E-A … UAT-E2E-AN plus UAT-E2E-AN-LIFECYCLE (**41**, non-additive)
**Machine evidence:** [`scenario-results.json`](verification/p022-b3/scenario-results.json)
**Human review:** **PENDING HUMAN REVIEW** for every row
**Production:** **NOT AUTHORIZED**

**Counts:** unique rows **161**; B3 catalogue IDs **120 PASS**; overlays **41 PASS**; FAIL **0**; BLOCKED **0**; NOT EXECUTED **0**.

| Scenario ID | Requirement | Role | Expected | Actual | Variance | Technical status | Evidence | Defect | Human review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `UAT-EXP-001` | EF01 | authorized actor | issuance disabled | False | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-002` | EF02 | DIRECTOR | category created | Travel Desk | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-003` | EF02 | authorized actor | case-insensitive duplicate rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-004` | EF02 | ADMIN | category edited | Travel Desk Updated | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-005` | EF02 | authorized actor | deactivate and reactivate | True | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-006` | EF47 | FINANCE | category create denied | 403 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-007` | EF02 | authorized actor | duplicate code rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-008` | EF02 | authorized actor | inactive category rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-009` | EF02 | authorized actor | historical category retained | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-010` | EF03 | authorized actor | draft has no number | None | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-011` | EF06 | authorized actor | required fields validated | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-012` | EF03 | authorized actor | EXP-YYYY-#### on submit | EXP-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-013` | EF08 | authorized actor | duplicate submit rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-014` | EF08 | authorized actor | missing evidence reason required | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-015` | EF27 | authorized actor | submission creates no payment | 0 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-016` | EF07 | authorized actor | draft amount editable | 150.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-017` | EF09 | authorized actor | valid PDF accepted | application/pdf | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-018` | EF09 | authorized actor | invalid extension rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-019` | EF09 | authorized actor | signature mismatch rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-020` | EF09 | authorized actor | oversized file rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-021` | EF09 | authorized actor | 11th attachment rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-022` | EF09 | authorized actor | path traversal sanitized | secret.pdf | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-023` | EF09 | DIRECTOR | confidential headers | private, no-store | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-024` | EF09 | FINANCE | unauthorized download denied | 404 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-025` | EF10 | DIRECTOR | authorized approval | APPROVED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-026` | EF11 | DIRECTOR | creator self-approval rejected | PENDING_APPROVAL | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-027` | EF12 | ADMIN | submitter self-approval rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-028` | EF13 | authorized actor | rejection preserves history | REJECTED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-029` | EF47 | MANAGER | unauthorized approval rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-030` | EF10 | authorized actor | duplicate approval rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-031` | EF14 | authorized actor | pending withdrawal returns draft | DRAFT | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-032` | EF14 | authorized actor | rejected expense resubmitted | PENDING_APPROVAL | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-033` | EF15 | authorized actor | approved terms not directly editable | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-034` | EF26 | authorized actor | vendor settlement 20000/0 | 20000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-035` | EF22 | authorized actor | EXPPAY identifier | EXPPAY-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-036` | EF23 | authorized actor | idempotent retry | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-037` | EF21 | authorized actor | approved modes accepted | 400.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-038` | EF21 | authorized actor | non-cash reference required | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-039` | EF21 | authorized actor | future payment date rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-040` | EF21 | authorized actor | backdate reason required | 2026-12-09 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-041` | EF27 | authorized actor | pending expense cannot be paid | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-042` | EF26 | authorized actor | rejected expense cannot be paid | N_A | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-043` | EF17 | authorized actor | reimbursement 2500 / payable 3500 | 3500.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-044` | EF17 | authorized actor | incompatible classification rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-045` | EF18 | authorized actor | retrospective pending before recognition | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-046` | EF18 | authorized actor | retrospective recognition 12000 | 12000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-047` | EF18 | authorized actor | retrospective remains single recognition | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-048` | EF47 | authorized actor | payment and reverse roles | matrix | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-049` | EF15 | authorized actor | approved amendment stays blocked | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-EXP-050` | EF50 | DIRECTOR | reports available; human review pending | 200 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-021` | EF05 | authorized actor | centre scoped recurring visibility follows expense centre rules | scoped | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-001` | EF28 | authorized actor | REC identifier | REC-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-002` | EF36 | authorized actor | future amount revised | 35000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-003` | EF31 | authorized actor | Jan 31 then Feb 28 then Mar 31 | ['2025-01-31', '2025-02-28', '2025-03-31'] | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-004` | EF31 | authorized actor | leap February 29 and March 31 restored | 2024-03-31 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-005` | EF31 | authorized actor | quarterly month-end | 2024-04-30 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-006` | EF31 | authorized actor | annual leap-year behavior | 2025-02-28 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-007` | EF31 | authorized actor | custom 10-day interval | 2026-01-11 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-008` | EF29 | authorized actor | half-yearly period identity | H:2026-H2 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-009` | EF33 | authorized actor | one draft generated | DRAFT | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-010` | EF33 | authorized actor | ORG_OBLIGATION classification | ORG_OBLIGATION | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-011` | EF33 | authorized actor | no automatic approval | DRAFT | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-012` | EF34 | authorized actor | no automatic payment | 0 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-013` | EF30 | authorized actor | duplicate generation prevented | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-014` | EF33 | authorized actor | generated expense remains draft | DRAFT | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-015` | EF29 | authorized actor | period key stable | M:2026-10 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-016` | EF29 | authorized actor | generated link preserved | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-017` | EF32 | authorized actor | skip requires reason | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-018` | EF32 | authorized actor | period skipped | SKIPPED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-019` | EF32 | authorized actor | template paused | PAUSED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-020` | EF32 | authorized actor | resume preserves skipped history | ACTIVE | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-022` | EF32 | authorized actor | skipped history unchanged | SKIPPED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-023` | EF47 | FINANCE | finance can create recurring | True | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-024` | EF47 | MANAGER | manager cannot pause | False | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-REC-025` | EF47 | COUNSELLOR | counsellor cannot view recurring | False | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-001` | EF36 | authorized actor | fixed agreement created | 10000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-002` | EF38 | authorized actor | FCA number on activation | FCA-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-003` | EF37 | authorized actor | percent agreement created | 40.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-004` | EF37 | authorized actor | invalid percentage rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-005` | EF47 | FINANCE | finance cannot manage agreements | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-006` | EF38 | authorized actor | centre preserved | B3A | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-007` | EF38 | authorized actor | draft revision does not rewrite active terms | 10000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-008` | EF38 | authorized actor | overlapping active agreement blocked | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-009` | EF39 | authorized actor | configuration is not an approved obligation | 0.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-010` | EF38 | authorized actor | agreement number preserved | FCA-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-011` | EF36 | authorized actor | fixed entitlement 10000 | 10000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-012` | EF36 | authorized actor | fixed amount unchanged by collections | 10000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-013` | EF37 | authorized actor | 40 percent of 50000 is 20000 | 20000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-014` | EF37 | authorized actor | basis is posted attributed collections | 50000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-015` | EF37 | authorized actor | reversed payment excluded | 50000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-016` | EF37 | authorized actor | null batch attribution excluded | 50000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-017` | EF39 | authorized actor | pending entitlement is not payable | None | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-018` | EF39 | authorized actor | FCE number on submit | FCE-2026-0002 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-019` | EF39 | authorized actor | duplicate entitlement retry returns same draft | 4 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-020` | EF39 | authorized actor | submitter recorded | 3 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-021` | EF40 | authorized actor | entitlement approved without payout | APPROVED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-022` | EF40 | authorized actor | self-approval rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-023` | EF40 | authorized actor | rejection recorded | REJECTED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-024` | EF47 | COUNSELLOR | counsellor cannot approve | False | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-025` | EF47 | FINANCE | finance cannot approve | False | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-026` | EF44 | authorized actor | partial payout 8000 | 8000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-027` | EF44 | authorized actor | paid 15000 payable 5000 | 5000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-028` | EF41 | authorized actor | overpayment rejected | ValidationError | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-029` | EF44 | authorized actor | fully paid 20000 | 20000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-030` | EF42 | authorized actor | FCPAY identifier | FCPAY-2026-0001 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-031` | EF35 | authorized actor | no expense created by payout | 0 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-032` | EF35 | authorized actor | no expense payment created | 0 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-033` | EF35 | authorized actor | no student payment created | 4 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-034` | EF43 | authorized actor | reversal creates no expense | REVERSED | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-035` | EF35 | authorized actor | student payments unchanged | 4 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-036` | EF40 | authorized actor | approval created no payout before recording | 0 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-037` | EF44 | authorized actor | configuration amount excluded from obligations | 60000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-038` | EF44 | authorized actor | agreement amount excluded until approval | 60000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-039` | EF45 | authorized actor | faculty obligations available | 4 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-040` | EF44 | authorized actor | pending excluded from approved amount | 10000.00 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-041` | EF44 | authorized actor | unpaid count available | 2 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-042` | EF44 | authorized actor | partially paid count available | 2 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-043` | EF45 | authorized actor | scheme breakdown | 2 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-044` | EF45 | authorized actor | centre breakdown | 1 | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-FCOMP-045` | EF46 | authorized actor | contribution unavailable without batch and not profit | Batch contribution before other expenses — not net profit | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-A` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-B` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-C` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-D` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-E` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-F` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-G` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-H` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-I` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-J` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-K` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-L` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-M` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-N` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-O` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-P` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-Q` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-R` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-S` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-T` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-U` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-V` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-W` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-X` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-Y` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-Z` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AA` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AB` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AC` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AD` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AE` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AF` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AG` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AH` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AI` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AJ` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AK` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AL` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AM` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AN` | EF01-EF50 | authorized actor | Integrated workflow covered by executed B3 services | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
| `UAT-E2E-AN-LIFECYCLE` | EF01-EF50 lifecycle | authorized actor | Monthly expenditure lifecycle reconciled | PASS | 0.00 | PASS | scenario-results.json | — | PENDING HUMAN REVIEW |
