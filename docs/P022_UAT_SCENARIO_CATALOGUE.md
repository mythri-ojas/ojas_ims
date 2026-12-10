# P022 UAT Scenario Catalogue

**Phase:** P022-A (catalogue / planning only)  
**Baseline HEAD (P021-BA):** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Schema:** `finance.0023 / accounts.0002`  
**P021-BA regression:** **1097 passed** (not business UAT)  
**Business UAT:** **NOT EXECUTED**  
**BA technical overlay:** all 565 unique identities have technical PASS evidence. Catalogue planning status remains the business status **NOT EXECUTED** until human review. Human business acceptance remains **PENDING REVIEW**.
**Production:** **NOT AUTHORIZED**  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [BR Traceability](P022_BUSINESS_REQUIREMENTS_TRACEABILITY_MATRIX.md) · [Roadmap](P022_UAT_EXECUTION_ROADMAP.md) · [Roles](P022_UAT_ROLE_AND_RESPONSIBILITY_MATRIX.md)

---

## 1. Scenario format fields (authorized record shape)

Every executed or planned scenario uses these fields (UA13–UA14):

| Field | Required | Notes |
| --- | --- | --- |
| Scenario ID | Yes | `UAT-{PREFIX}-{nnn}` using Master Plan prefixes |
| Title | Yes | Short business action name |
| Module / prefix | Yes | Auth, Dues, etc. |
| Phase | Yes | P022-B1…B5 / BA |
| Priority | Yes | Critical / High / Medium / Low |
| Role / actor | Yes | Application role + seeded username when known |
| Requirement refs | Yes | Domain IDs and/or `C##` (namespaced on collisions) |
| Preconditions | Yes | Env + seed + gates |
| Test data | Yes | Synthetic entities only |
| Steps | Yes | Numbered executor actions |
| Expected outcome | Yes | Observable pass criteria |
| Evidence | Yes | Path/notes under `docs/verification/p022-*` |
| Status | Yes | NOT EXECUTED / PASS / FAIL / BLOCKED / DEFERRED |
| Defect ID | If FAIL | `UAT-DEF-###` per defect process |

P022-A default for all business scenarios: **Status = NOT EXECUTED**. No PASS from regression alone.

---

## 2. Planned counts (from Master Plan — total **565**, not 600)

The module table below is the authoritative planned inventory and sums to **565**. A “**600**” claim is an **arithmetic error**. Unique numbered catalogue IDs = **565**, including `UAT-E2E-001…015`. Letter-catalogue **E2E A–AD** (section 5) and `UAT-DAY-*` (section 4) are **overlays** — mandatory where noted, but **not additive** to 565.

**P022-B1 candidate set:** AUTH25 + DASH20 + ENQ30 + COURSE15 + FAC20 + BATCH25 + **ADM30** = **165**. ADM is **authorized for B1 execution** under P022-B1 even though P022-A originally mapped ADM primarily to B2. See [`P022_B1_SCENARIO_EXECUTION_MATRIX.md`](P022_B1_SCENARIO_EXECUTION_MATRIX.md).

| Prefix | Module focus | Planned count | Target phase |
| --- | --- | ---: | --- |
| UAT-AUTH | Auth / session | 25 | B1/B5 |
| UAT-DASH | Operations dashboard | 20 | B1/B4 |
| UAT-ENQ | Enquiry | 30 | B1 |
| UAT-COURSE | Course master | 15 | B1 |
| UAT-FAC | Faculty master | 20 | B1 |
| UAT-BATCH | Batch | 25 | B1 |
| UAT-ADM | Admission | 30 | **B1** (authorized) / residual B2 |
| UAT-PAY | Payments | 40 | B2 |
| UAT-RCT | Receipts (synthetic) | 25 | B2 |
| UAT-DUES | Fee dues / schedules | 55 | B2 |
| UAT-FUP | Fee follow-up | 45 | B2 |
| UAT-EXP | Expenses | 50 | B3 |
| UAT-REC | Recurring expenses | 25 | B3 |
| UAT-FCOMP | Faculty compensation | 45 | B3 |
| UAT-UFIN | Unified finance | 50 | B4 |
| UAT-CENTRE | Centre membership | 30 | B1/B5 |
| UAT-UX | Responsive / negatives | 20 | B5 |
| UAT-E2E | Cross-module journeys | 15 | B2–BA |
| **Total** | | **565** | |

Letter-catalogue **E2E A–AD** (section 5) is a **mandatory overlay** for centre/security re-validation and is tracked separately from `UAT-E2E-001…015` (not additive to 565).

---

## 3. Module scenario inventories

Each row is planned only. Status is **NOT EXECUTED** for every ID.

### UAT-AUTH — Auth / session (25)

Default role focus: `uat_director / uat_inactive` · Default requirement refs: `C17; C99–C100; SEC-SR01` · Phase: `B1/B5`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-AUTH-001` | Successful login/logout/password-change happy paths — case 001 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-002` | Successful login/logout/password-change happy paths — case 002 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-003` | Successful login/logout/password-change happy paths — case 003 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-004` | Successful login/logout/password-change happy paths — case 004 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-005` | Successful login/logout/password-change happy paths — case 005 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-006` | Inactive / revoked / wrong-password negatives — case 006 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-007` | Inactive / revoked / wrong-password negatives — case 007 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-008` | Inactive / revoked / wrong-password negatives — case 008 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-009` | Inactive / revoked / wrong-password negatives — case 009 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-010` | Inactive / revoked / wrong-password negatives — case 010 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-011` | Login throttle threshold and temporary restriction — case 011 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-012` | Login throttle threshold and temporary restriction — case 012 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-013` | Login throttle threshold and temporary restriction — case 013 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-014` | Login throttle threshold and temporary restriction — case 014 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-015` | Login throttle threshold and temporary restriction — case 015 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-016` | Idle and absolute session lifetime enforcement — case 016 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-017` | Idle and absolute session lifetime enforcement — case 017 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-018` | Idle and absolute session lifetime enforcement — case 018 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-019` | Idle and absolute session lifetime enforcement — case 019 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-020` | Idle and absolute session lifetime enforcement — case 020 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-021` | CSRF logout and generic failure messaging — case 021 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-022` | CSRF logout and generic failure messaging — case 022 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-023` | CSRF logout and generic failure messaging — case 023 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-024` | CSRF logout and generic failure messaging — case 024 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |
| `UAT-AUTH-025` | CSRF logout and generic failure messaging — case 025 | uat_director / uat_inactive | C17; C99–C100; SEC-SR01 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-AUTH-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-AUTH-001` |
| Title | Successful login/logout/password-change happy paths — case 001 |
| Module / prefix | Auth / session (`UAT-AUTH`) |
| Phase | B1/B5 |
| Priority | High |
| Role / actor | uat_director / uat_inactive |
| Requirement refs | C17; C99–C100; SEC-SR01 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-DASH — Operations dashboard (20)

Default role focus: `uat_director / uat_finance` · Default requirement refs: `C18; DB01–DB12; UD*; DE*; FD* dash` · Phase: `B1/B4`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-DASH-001` | Enquiry KPI tiles vs authoritative queries — case 001 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-002` | Enquiry KPI tiles vs authoritative queries — case 002 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-003` | Enquiry KPI tiles vs authoritative queries — case 003 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-004` | Enquiry KPI tiles vs authoritative queries — case 004 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-005` | Enquiry KPI tiles vs authoritative queries — case 005 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-006` | Fee dues / follow-up dashboard strip — case 006 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-007` | Fee dues / follow-up dashboard strip — case 007 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-008` | Fee dues / follow-up dashboard strip — case 008 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-009` | Fee dues / follow-up dashboard strip — case 009 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-010` | Fee dues / follow-up dashboard strip — case 010 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-011` | Expense overview tiles (authorized roles) — case 011 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-012` | Expense overview tiles (authorized roles) — case 012 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-013` | Expense overview tiles (authorized roles) — case 013 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-014` | Expense overview tiles (authorized roles) — case 014 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-015` | Expense overview tiles (authorized roles) — case 015 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-016` | Faculty compensation dashboard strip — case 016 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-017` | Faculty compensation dashboard strip — case 017 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-018` | Faculty compensation dashboard strip — case 018 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-019` | Unified finance tiles; unavailable ≠ zero — case 019 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |
| `UAT-DASH-020` | Unified finance tiles; unavailable ≠ zero — case 020 | uat_director / uat_finance | C18; DB01–DB12; UD*; DE*; FD* dash | NOT EXECUTED |

### Representative fully specified scenario — `UAT-DASH-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-DASH-001` |
| Title | Enquiry KPI tiles vs authoritative queries — case 001 |
| Module / prefix | Operations dashboard (`UAT-DASH`) |
| Phase | B1/B4 |
| Priority | High |
| Role / actor | uat_director / uat_finance |
| Requirement refs | C18; DB01–DB12; UD*; DE*; FD* dash |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-ENQ — Enquiry (30)

Default role focus: `uat_counsellor / uat_manager` · Default requirement refs: `C19–C21` · Phase: `B1`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-ENQ-001` | Create enquiry validation and persistence — case 001 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-002` | Create enquiry validation and persistence — case 002 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-003` | Create enquiry validation and persistence — case 003 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-004` | Create enquiry validation and persistence — case 004 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-005` | Create enquiry validation and persistence — case 005 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-006` | Create enquiry validation and persistence — case 006 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-007` | Create enquiry validation and persistence — case 007 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-008` | Create enquiry validation and persistence — case 008 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-009` | List/filter/search and status transitions — case 009 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-010` | List/filter/search and status transitions — case 010 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-011` | List/filter/search and status transitions — case 011 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-012` | List/filter/search and status transitions — case 012 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-013` | List/filter/search and status transitions — case 013 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-014` | List/filter/search and status transitions — case 014 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-015` | List/filter/search and status transitions — case 015 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-016` | List/filter/search and status transitions — case 016 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-017` | Follow-up recording and overdue handling — case 017 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-018` | Follow-up recording and overdue handling — case 018 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-019` | Follow-up recording and overdue handling — case 019 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-020` | Follow-up recording and overdue handling — case 020 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-021` | Follow-up recording and overdue handling — case 021 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-022` | Follow-up recording and overdue handling — case 022 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-023` | Follow-up recording and overdue handling — case 023 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-024` | Follow-up recording and overdue handling — case 024 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-025` | Role allow/deny for enquiry manage — case 025 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-026` | Role allow/deny for enquiry manage — case 026 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-027` | Role allow/deny for enquiry manage — case 027 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-028` | Role allow/deny for enquiry manage — case 028 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-029` | Converted status without premature admission claim — case 029 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |
| `UAT-ENQ-030` | Converted status without premature admission claim — case 030 | uat_counsellor / uat_manager | C19–C21 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-ENQ-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-ENQ-001` |
| Title | Create enquiry validation and persistence — case 001 |
| Module / prefix | Enquiry (`UAT-ENQ`) |
| Phase | B1 |
| Priority | High |
| Role / actor | uat_counsellor / uat_manager |
| Requirement refs | C19–C21 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-COURSE — Course master (15)

Default role focus: `uat_admin / uat_manager` · Default requirement refs: `C22` · Phase: `B1`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-COURSE-001` | Create/edit course master fields — case 001 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-002` | Create/edit course master fields — case 002 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-003` | Create/edit course master fields — case 003 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-004` | Create/edit course master fields — case 004 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-005` | Create/edit course master fields — case 005 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-006` | Active/inactive gating on enrolment paths — case 006 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-007` | Active/inactive gating on enrolment paths — case 007 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-008` | Active/inactive gating on enrolment paths — case 008 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-009` | Active/inactive gating on enrolment paths — case 009 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-010` | Active/inactive gating on enrolment paths — case 010 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-011` | Role allow/deny for course manage — case 011 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-012` | Role allow/deny for course manage — case 012 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-013` | Role allow/deny for course manage — case 013 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-014` | Role allow/deny for course manage — case 014 | uat_admin / uat_manager | C22 | NOT EXECUTED |
| `UAT-COURSE-015` | Role allow/deny for course manage — case 015 | uat_admin / uat_manager | C22 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-COURSE-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-COURSE-001` |
| Title | Create/edit course master fields — case 001 |
| Module / prefix | Course master (`UAT-COURSE`) |
| Phase | B1 |
| Priority | High |
| Role / actor | uat_admin / uat_manager |
| Requirement refs | C22 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-FAC — Faculty master (20)

Default role focus: `uat_admin / uat_manager` · Default requirement refs: `C23` · Phase: `B1`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-FAC-001` | Create/edit faculty master — case 001 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-002` | Create/edit faculty master — case 002 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-003` | Create/edit faculty master — case 003 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-004` | Create/edit faculty master — case 004 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-005` | Create/edit faculty master — case 005 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-006` | Create/edit faculty master — case 006 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-007` | Active/inactive faculty visibility — case 007 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-008` | Active/inactive faculty visibility — case 008 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-009` | Active/inactive faculty visibility — case 009 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-010` | Active/inactive faculty visibility — case 010 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-011` | Active/inactive faculty visibility — case 011 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-012` | Active/inactive faculty visibility — case 012 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-013` | Role allow/deny for faculty master — case 013 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-014` | Role allow/deny for faculty master — case 014 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-015` | Role allow/deny for faculty master — case 015 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-016` | Role allow/deny for faculty master — case 016 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-017` | Confirm compensation payout screens are out of this prefix — case 017 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-018` | Confirm compensation payout screens are out of this prefix — case 018 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-019` | Confirm compensation payout screens are out of this prefix — case 019 | uat_admin / uat_manager | C23 | NOT EXECUTED |
| `UAT-FAC-020` | Confirm compensation payout screens are out of this prefix — case 020 | uat_admin / uat_manager | C23 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-FAC-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-FAC-001` |
| Title | Create/edit faculty master — case 001 |
| Module / prefix | Faculty master (`UAT-FAC`) |
| Phase | B1 |
| Priority | High |
| Role / actor | uat_admin / uat_manager |
| Requirement refs | C23 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-BATCH — Batch (25)

Default role focus: `uat_manager / uat_admin` · Default requirement refs: `C24` · Phase: `B1`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-BATCH-001` | Create/edit batch and status lifecycle — case 001 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-002` | Create/edit batch and status lifecycle — case 002 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-003` | Create/edit batch and status lifecycle — case 003 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-004` | Create/edit batch and status lifecycle — case 004 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-005` | Create/edit batch and status lifecycle — case 005 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-006` | Create/edit batch and status lifecycle — case 006 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-007` | Create/edit batch and status lifecycle — case 007 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-008` | Create/edit batch and status lifecycle — case 008 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-009` | Capacity constraints and enrolment impact — case 009 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-010` | Capacity constraints and enrolment impact — case 010 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-011` | Capacity constraints and enrolment impact — case 011 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-012` | Capacity constraints and enrolment impact — case 012 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-013` | Capacity constraints and enrolment impact — case 013 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-014` | Capacity constraints and enrolment impact — case 014 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-015` | Capacity constraints and enrolment impact — case 015 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-016` | Capacity constraints and enrolment impact — case 016 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-017` | Role allow/deny for batch manage/cancel — case 017 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-018` | Role allow/deny for batch manage/cancel — case 018 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-019` | Role allow/deny for batch manage/cancel — case 019 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-020` | Role allow/deny for batch manage/cancel — case 020 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-021` | Role allow/deny for batch manage/cancel — case 021 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-022` | Role allow/deny for batch manage/cancel — case 022 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-023` | Centre-scoped batch visibility where applicable — case 023 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-024` | Centre-scoped batch visibility where applicable — case 024 | uat_manager / uat_admin | C24 | NOT EXECUTED |
| `UAT-BATCH-025` | Centre-scoped batch visibility where applicable — case 025 | uat_manager / uat_admin | C24 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-BATCH-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-BATCH-001` |
| Title | Create/edit batch and status lifecycle — case 001 |
| Module / prefix | Batch (`UAT-BATCH`) |
| Phase | B1 |
| Priority | High |
| Role / actor | uat_manager / uat_admin |
| Requirement refs | C24 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-ADM — Admission (30)

Default role focus: `uat_manager / uat_admin` · Default requirement refs: `C25` · Phase: `B1` (authorized under P022-B1; P022-A planned B2) · Execution status: see [`P022_B1_SCENARIO_EXECUTION_MATRIX.md`](P022_B1_SCENARIO_EXECUTION_MATRIX.md)

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-ADM-001` | Create admission from eligible enquiry — case 001 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-002` | Create admission from eligible enquiry — case 002 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-003` | Create admission from eligible enquiry — case 003 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-004` | Create admission from eligible enquiry — case 004 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-005` | Create admission from eligible enquiry — case 005 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-006` | Create admission from eligible enquiry — case 006 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-007` | Create admission from eligible enquiry — case 007 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-008` | Create admission from eligible enquiry — case 008 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-009` | Agreed fee server-side integrity — case 009 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-010` | Agreed fee server-side integrity — case 010 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-011` | Agreed fee server-side integrity — case 011 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-012` | Agreed fee server-side integrity — case 012 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-013` | Agreed fee server-side integrity — case 013 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-014` | Agreed fee server-side integrity — case 014 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-015` | Agreed fee server-side integrity — case 015 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-016` | Agreed fee server-side integrity — case 016 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-017` | Capacity and status gates — case 017 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-018` | Capacity and status gates — case 018 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-019` | Capacity and status gates — case 019 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-020` | Capacity and status gates — case 020 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-021` | Capacity and status gates — case 021 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-022` | Capacity and status gates — case 022 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-023` | Capacity and status gates — case 023 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-024` | Capacity and status gates — case 024 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-025` | Role allow/deny for admission manage/cancel — case 025 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-026` | Role allow/deny for admission manage/cancel — case 026 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-027` | Role allow/deny for admission manage/cancel — case 027 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-028` | Role allow/deny for admission manage/cancel — case 028 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-029` | Role allow/deny for admission manage/cancel — case 029 | uat_manager / uat_admin | C25 | NOT EXECUTED |
| `UAT-ADM-030` | Role allow/deny for admission manage/cancel — case 030 | uat_manager / uat_admin | C25 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-ADM-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-ADM-001` |
| Title | Create admission from eligible enquiry — case 001 |
| Module / prefix | Admission (`UAT-ADM`) |
| Phase | B1 (authorized; residual depth may remain in B2) |
| Priority | High |
| Role / actor | uat_manager / uat_admin |
| Requirement refs | C25 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-PAY — Payments (40)

Default role focus: `uat_finance / uat_director` · Default requirement refs: `C26–C30; SR01–SR04 fee-edit` · Phase: `B2`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-PAY-001` | Record payment happy paths and modes — case 001 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-002` | Record payment happy paths and modes — case 002 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-003` | Record payment happy paths and modes — case 003 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-004` | Record payment happy paths and modes — case 004 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-005` | Record payment happy paths and modes — case 005 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-006` | Record payment happy paths and modes — case 006 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-007` | Record payment happy paths and modes — case 007 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-008` | Record payment happy paths and modes — case 008 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-009` | Record payment happy paths and modes — case 009 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-010` | Record payment happy paths and modes — case 010 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-011` | Fee-change request/approve gates — case 011 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-012` | Fee-change request/approve gates — case 012 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-013` | Fee-change request/approve gates — case 013 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-014` | Fee-change request/approve gates — case 014 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-015` | Fee-change request/approve gates — case 015 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-016` | Fee-change request/approve gates — case 016 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-017` | Fee-change request/approve gates — case 017 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-018` | Fee-change request/approve gates — case 018 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-019` | Fee-change request/approve gates — case 019 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-020` | Fee-change request/approve gates — case 020 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-021` | Approved payment reverse + audit — case 021 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-022` | Approved payment reverse + audit — case 022 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-023` | Approved payment reverse + audit — case 023 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-024` | Approved payment reverse + audit — case 024 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-025` | Approved payment reverse + audit — case 025 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-026` | Approved payment reverse + audit — case 026 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-027` | Approved payment reverse + audit — case 027 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-028` | Approved payment reverse + audit — case 028 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-029` | Approved payment reverse + audit — case 029 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-030` | Approved payment reverse + audit — case 030 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-031` | Denied refund/partial-reverse paths (expected) — case 031 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-032` | Denied refund/partial-reverse paths (expected) — case 032 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-033` | Denied refund/partial-reverse paths (expected) — case 033 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-034` | Denied refund/partial-reverse paths (expected) — case 034 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-035` | Denied refund/partial-reverse paths (expected) — case 035 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-036` | Denied refund/partial-reverse paths (expected) — case 036 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-037` | Role allow/deny for collect/reverse — case 037 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-038` | Role allow/deny for collect/reverse — case 038 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-039` | Role allow/deny for collect/reverse — case 039 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |
| `UAT-PAY-040` | Role allow/deny for collect/reverse — case 040 | uat_finance / uat_director | C26–C30; SR01–SR04 fee-edit | NOT EXECUTED |

### Representative fully specified scenario — `UAT-PAY-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-PAY-001` |
| Title | Record payment happy paths and modes — case 001 |
| Module / prefix | Payments (`UAT-PAY`) |
| Phase | B2 |
| Priority | High |
| Role / actor | uat_finance / uat_director |
| Requirement refs | C26–C30; SR01–SR04 fee-edit |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-RCT — Receipts (synthetic) (25)

Default role focus: `uat_finance` · Default requirement refs: `C31–C32; FS*` · Phase: `B2`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-RCT-001` | Synthetic receipt issue path — case 001 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-002` | Synthetic receipt issue path — case 002 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-003` | Synthetic receipt issue path — case 003 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-004` | Synthetic receipt issue path — case 004 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-005` | Synthetic receipt issue path — case 005 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-006` | Synthetic receipt issue path — case 006 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-007` | Synthetic receipt issue path — case 007 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-008` | Synthetic receipt issue path — case 008 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-009` | Void/reprint where gated — case 009 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-010` | Void/reprint where gated — case 010 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-011` | Void/reprint where gated — case 011 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-012` | Void/reprint where gated — case 012 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-013` | Void/reprint where gated — case 013 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-014` | Void/reprint where gated — case 014 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-015` | Operational MOT issuance blocked (expected) — case 015 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-016` | Operational MOT issuance blocked (expected) — case 016 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-017` | Operational MOT issuance blocked (expected) — case 017 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-018` | Operational MOT issuance blocked (expected) — case 018 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-019` | Operational MOT issuance blocked (expected) — case 019 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-020` | Operational MOT issuance blocked (expected) — case 020 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-021` | Receipt view/print authorization — case 021 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-022` | Receipt view/print authorization — case 022 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-023` | Receipt view/print authorization — case 023 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-024` | Receipt view/print authorization — case 024 | uat_finance | C31–C32; FS* | NOT EXECUTED |
| `UAT-RCT-025` | Receipt view/print authorization — case 025 | uat_finance | C31–C32; FS* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-RCT-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-RCT-001` |
| Title | Synthetic receipt issue path — case 001 |
| Module / prefix | Receipts (synthetic) (`UAT-RCT`) |
| Phase | B2 |
| Priority | High |
| Role / actor | uat_finance |
| Requirement refs | C31–C32; FS* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-DUES — Fee dues / schedules (55)

Default role focus: `uat_finance / uat_manager` · Default requirement refs: `FD-01–FD-11; RC*; OD*` · Phase: `B2`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-DUES-001` | Outstanding dues portfolio views — case 001 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-002` | Outstanding dues portfolio views — case 002 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-003` | Outstanding dues portfolio views — case 003 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-004` | Outstanding dues portfolio views — case 004 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-005` | Outstanding dues portfolio views — case 005 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-006` | Outstanding dues portfolio views — case 006 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-007` | Outstanding dues portfolio views — case 007 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-008` | Outstanding dues portfolio views — case 008 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-009` | Outstanding dues portfolio views — case 009 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-010` | Outstanding dues portfolio views — case 010 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-011` | Schedule configuration and versioning — case 011 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-012` | Schedule configuration and versioning — case 012 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-013` | Schedule configuration and versioning — case 013 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-014` | Schedule configuration and versioning — case 014 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-015` | Schedule configuration and versioning — case 015 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-016` | Schedule configuration and versioning — case 016 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-017` | Schedule configuration and versioning — case 017 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-018` | Schedule configuration and versioning — case 018 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-019` | Schedule configuration and versioning — case 019 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-020` | Schedule configuration and versioning — case 020 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-021` | Reconciliation / review events (RC*) — case 021 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-022` | Reconciliation / review events (RC*) — case 022 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-023` | Reconciliation / review events (RC*) — case 023 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-024` | Reconciliation / review events (RC*) — case 024 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-025` | Reconciliation / review events (RC*) — case 025 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-026` | Reconciliation / review events (RC*) — case 026 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-027` | Reconciliation / review events (RC*) — case 027 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-028` | Reconciliation / review events (RC*) — case 028 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-029` | Reconciliation / review events (RC*) — case 029 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-030` | Reconciliation / review events (RC*) — case 030 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-031` | Due/overdue/aging classification (OD*) — case 031 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-032` | Due/overdue/aging classification (OD*) — case 032 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-033` | Due/overdue/aging classification (OD*) — case 033 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-034` | Due/overdue/aging classification (OD*) — case 034 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-035` | Due/overdue/aging classification (OD*) — case 035 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-036` | Due/overdue/aging classification (OD*) — case 036 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-037` | Due/overdue/aging classification (OD*) — case 037 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-038` | Due/overdue/aging classification (OD*) — case 038 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-039` | Due/overdue/aging classification (OD*) — case 039 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-040` | Due/overdue/aging classification (OD*) — case 040 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-041` | Activation fail-closed (RC16/OD22 expected) — case 041 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-042` | Activation fail-closed (RC16/OD22 expected) — case 042 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-043` | Activation fail-closed (RC16/OD22 expected) — case 043 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-044` | Activation fail-closed (RC16/OD22 expected) — case 044 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-045` | Activation fail-closed (RC16/OD22 expected) — case 045 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-046` | Activation fail-closed (RC16/OD22 expected) — case 046 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-047` | Activation fail-closed (RC16/OD22 expected) — case 047 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-048` | Activation fail-closed (RC16/OD22 expected) — case 048 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-049` | Activation fail-closed (RC16/OD22 expected) — case 049 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-050` | Activation fail-closed (RC16/OD22 expected) — case 050 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-051` | Workspace metrics vs helpers — case 051 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-052` | Workspace metrics vs helpers — case 052 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-053` | Workspace metrics vs helpers — case 053 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-054` | Workspace metrics vs helpers — case 054 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |
| `UAT-DUES-055` | Workspace metrics vs helpers — case 055 | uat_finance / uat_manager | FD-01–FD-11; RC*; OD* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-DUES-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-DUES-001` |
| Title | Outstanding dues portfolio views — case 001 |
| Module / prefix | Fee dues / schedules (`UAT-DUES`) |
| Phase | B2 |
| Priority | High |
| Role / actor | uat_finance / uat_manager |
| Requirement refs | FD-01–FD-11; RC*; OD* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-FUP — Fee follow-up (45)

Default role focus: `uat_counsellor / uat_manager` · Default requirement refs: `FU*; FC fee-ns; FP*; CL*` · Phase: `B2`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-FUP-001` | Follow-up foundation / one OPEN rules — case 001 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-002` | Follow-up foundation / one OPEN rules — case 002 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-003` | Follow-up foundation / one OPEN rules — case 003 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-004` | Follow-up foundation / one OPEN rules — case 004 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-005` | Follow-up foundation / one OPEN rules — case 005 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-006` | Follow-up foundation / one OPEN rules — case 006 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-007` | Follow-up foundation / one OPEN rules — case 007 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-008` | Follow-up foundation / one OPEN rules — case 008 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-009` | Create/assign/reassign (fee FC ns) — case 009 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-010` | Create/assign/reassign (fee FC ns) — case 010 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-011` | Create/assign/reassign (fee FC ns) — case 011 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-012` | Create/assign/reassign (fee FC ns) — case 012 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-013` | Create/assign/reassign (fee FC ns) — case 013 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-014` | Create/assign/reassign (fee FC ns) — case 014 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-015` | Create/assign/reassign (fee FC ns) — case 015 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-016` | Create/assign/reassign (fee FC ns) — case 016 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-017` | Promises and interactions (FP*) — case 017 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-018` | Promises and interactions (FP*) — case 018 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-019` | Promises and interactions (FP*) — case 019 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-020` | Promises and interactions (FP*) — case 020 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-021` | Promises and interactions (FP*) — case 021 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-022` | Promises and interactions (FP*) — case 022 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-023` | Promises and interactions (FP*) — case 023 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-024` | Promises and interactions (FP*) — case 024 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-025` | Promises and interactions (FP*) — case 025 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-026` | Promises and interactions (FP*) — case 026 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-027` | Closure/settlement/reopen (CL*) — case 027 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-028` | Closure/settlement/reopen (CL*) — case 028 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-029` | Closure/settlement/reopen (CL*) — case 029 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-030` | Closure/settlement/reopen (CL*) — case 030 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-031` | Closure/settlement/reopen (CL*) — case 031 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-032` | Closure/settlement/reopen (CL*) — case 032 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-033` | Closure/settlement/reopen (CL*) — case 033 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-034` | Closure/settlement/reopen (CL*) — case 034 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-035` | Closure/settlement/reopen (CL*) — case 035 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-036` | Closure/settlement/reopen (CL*) — case 036 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-037` | Closure/settlement/reopen (CL*) — case 037 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-038` | Closure/settlement/reopen (CL*) — case 038 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-039` | Role allow/deny + history visibility — case 039 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-040` | Role allow/deny + history visibility — case 040 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-041` | Role allow/deny + history visibility — case 041 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-042` | Role allow/deny + history visibility — case 042 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-043` | Role allow/deny + history visibility — case 043 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-044` | Role allow/deny + history visibility — case 044 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |
| `UAT-FUP-045` | Role allow/deny + history visibility — case 045 | uat_counsellor / uat_manager | FU*; FC fee-ns; FP*; CL* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-FUP-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-FUP-001` |
| Title | Follow-up foundation / one OPEN rules — case 001 |
| Module / prefix | Fee follow-up (`UAT-FUP`) |
| Phase | B2 |
| Priority | High |
| Role / actor | uat_counsellor / uat_manager |
| Requirement refs | FU*; FC fee-ns; FP*; CL* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-EXP — Expenses (50)

Default role focus: `uat_finance / uat_director` · Default requirement refs: `EX01–EX22; ER*; DE*` · Phase: `B3`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-EXP-001` | Draft expense create/submit/attachments — case 001 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-002` | Draft expense create/submit/attachments — case 002 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-003` | Draft expense create/submit/attachments — case 003 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-004` | Draft expense create/submit/attachments — case 004 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-005` | Draft expense create/submit/attachments — case 005 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-006` | Draft expense create/submit/attachments — case 006 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-007` | Draft expense create/submit/attachments — case 007 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-008` | Draft expense create/submit/attachments — case 008 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-009` | Draft expense create/submit/attachments — case 009 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-010` | Draft expense create/submit/attachments — case 010 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-011` | Approval lifecycle allow/deny — case 011 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-012` | Approval lifecycle allow/deny — case 012 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-013` | Approval lifecycle allow/deny — case 013 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-014` | Approval lifecycle allow/deny — case 014 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-015` | Approval lifecycle allow/deny — case 015 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-016` | Approval lifecycle allow/deny — case 016 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-017` | Approval lifecycle allow/deny — case 017 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-018` | Approval lifecycle allow/deny — case 018 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-019` | Approval lifecycle allow/deny — case 019 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-020` | Approval lifecycle allow/deny — case 020 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-021` | Payment posting and reverse — case 021 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-022` | Payment posting and reverse — case 022 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-023` | Payment posting and reverse — case 023 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-024` | Payment posting and reverse — case 024 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-025` | Payment posting and reverse — case 025 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-026` | Payment posting and reverse — case 026 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-027` | Payment posting and reverse — case 027 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-028` | Payment posting and reverse — case 028 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-029` | Payment posting and reverse — case 029 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-030` | Payment posting and reverse — case 030 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-031` | Centre isolation on expense objects — case 031 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-032` | Centre isolation on expense objects — case 032 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-033` | Centre isolation on expense objects — case 033 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-034` | Centre isolation on expense objects — case 034 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-035` | Centre isolation on expense objects — case 035 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-036` | Centre isolation on expense objects — case 036 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-037` | Centre isolation on expense objects — case 037 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-038` | Centre isolation on expense objects — case 038 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-039` | Centre isolation on expense objects — case 039 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-040` | Centre isolation on expense objects — case 040 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-041` | Reimbursement vs vendor classification — case 041 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-042` | Reimbursement vs vendor classification — case 042 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-043` | Reimbursement vs vendor classification — case 043 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-044` | Reimbursement vs vendor classification — case 044 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-045` | Reimbursement vs vendor classification — case 045 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-046` | Reimbursement vs vendor classification — case 046 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-047` | Deferred amendments/advances/exports not defects — case 047 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-048` | Deferred amendments/advances/exports not defects — case 048 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-049` | Deferred amendments/advances/exports not defects — case 049 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |
| `UAT-EXP-050` | Deferred amendments/advances/exports not defects — case 050 | uat_finance / uat_director | EX01–EX22; ER*; DE* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-EXP-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-EXP-001` |
| Title | Draft expense create/submit/attachments — case 001 |
| Module / prefix | Expenses (`UAT-EXP`) |
| Phase | B3 |
| Priority | High |
| Role / actor | uat_finance / uat_director |
| Requirement refs | EX01–EX22; ER*; DE* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-REC — Recurring expenses (25)

Default role focus: `uat_finance / uat_manager` · Default requirement refs: `RE01–RE25` · Phase: `B3`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-REC-001` | Template create/edit — case 001 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-002` | Template create/edit — case 002 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-003` | Template create/edit — case 003 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-004` | Template create/edit — case 004 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-005` | Template create/edit — case 005 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-006` | Template create/edit — case 006 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-007` | Template create/edit — case 007 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-008` | Template create/edit — case 008 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-009` | Generate occurrences (no auto-pay) — case 009 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-010` | Generate occurrences (no auto-pay) — case 010 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-011` | Generate occurrences (no auto-pay) — case 011 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-012` | Generate occurrences (no auto-pay) — case 012 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-013` | Generate occurrences (no auto-pay) — case 013 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-014` | Generate occurrences (no auto-pay) — case 014 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-015` | Generate occurrences (no auto-pay) — case 015 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-016` | Generate occurrences (no auto-pay) — case 016 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-017` | Skip/pause and centre scope — case 017 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-018` | Skip/pause and centre scope — case 018 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-019` | Skip/pause and centre scope — case 019 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-020` | Skip/pause and centre scope — case 020 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-021` | Skip/pause and centre scope — case 021 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-022` | Skip/pause and centre scope — case 022 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-023` | Role allow/deny for recurring — case 023 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-024` | Role allow/deny for recurring — case 024 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |
| `UAT-REC-025` | Role allow/deny for recurring — case 025 | uat_finance / uat_manager | RE01–RE25 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-REC-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-REC-001` |
| Title | Template create/edit — case 001 |
| Module / prefix | Recurring expenses (`UAT-REC`) |
| Phase | B3 |
| Priority | High |
| Role / actor | uat_finance / uat_manager |
| Requirement refs | RE01–RE25 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-FCOMP — Faculty compensation (45)

Default role focus: `uat_finance / uat_director` · Default requirement refs: `FC01–FC22 faculty-ns; FR*` · Phase: `B3`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-FCOMP-001` | Agreement create (fixed/percent) — case 001 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-002` | Agreement create (fixed/percent) — case 002 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-003` | Agreement create (fixed/percent) — case 003 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-004` | Agreement create (fixed/percent) — case 004 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-005` | Agreement create (fixed/percent) — case 005 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-006` | Agreement create (fixed/percent) — case 006 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-007` | Agreement create (fixed/percent) — case 007 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-008` | Agreement create (fixed/percent) — case 008 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-009` | Agreement create (fixed/percent) — case 009 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-010` | Agreement create (fixed/percent) — case 010 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-011` | Entitlement draft/approve — case 011 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-012` | Entitlement draft/approve — case 012 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-013` | Entitlement draft/approve — case 013 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-014` | Entitlement draft/approve — case 014 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-015` | Entitlement draft/approve — case 015 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-016` | Entitlement draft/approve — case 016 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-017` | Entitlement draft/approve — case 017 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-018` | Entitlement draft/approve — case 018 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-019` | Entitlement draft/approve — case 019 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-020` | Entitlement draft/approve — case 020 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-021` | Payout/partial payout/reverse — case 021 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-022` | Payout/partial payout/reverse — case 022 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-023` | Payout/partial payout/reverse — case 023 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-024` | Payout/partial payout/reverse — case 024 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-025` | Payout/partial payout/reverse — case 025 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-026` | Payout/partial payout/reverse — case 026 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-027` | Payout/partial payout/reverse — case 027 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-028` | Payout/partial payout/reverse — case 028 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-029` | Payout/partial payout/reverse — case 029 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-030` | Payout/partial payout/reverse — case 030 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-031` | EX20 separation from Expense domain — case 031 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-032` | EX20 separation from Expense domain — case 032 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-033` | EX20 separation from Expense domain — case 033 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-034` | EX20 separation from Expense domain — case 034 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-035` | EX20 separation from Expense domain — case 035 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-036` | EX20 separation from Expense domain — case 036 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-037` | EX20 separation from Expense domain — case 037 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-038` | EX20 separation from Expense domain — case 038 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-039` | Reporting/dashboard strip checks — case 039 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-040` | Reporting/dashboard strip checks — case 040 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-041` | Reporting/dashboard strip checks — case 041 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-042` | Reporting/dashboard strip checks — case 042 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-043` | Reporting/dashboard strip checks — case 043 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-044` | Reporting/dashboard strip checks — case 044 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |
| `UAT-FCOMP-045` | Reporting/dashboard strip checks — case 045 | uat_finance / uat_director | FC01–FC22 faculty-ns; FR* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-FCOMP-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-FCOMP-001` |
| Title | Agreement create (fixed/percent) — case 001 |
| Module / prefix | Faculty compensation (`UAT-FCOMP`) |
| Phase | B3 |
| Priority | High |
| Role / actor | uat_finance / uat_director |
| Requirement refs | FC01–FC22 faculty-ns; FR* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-UFIN — Unified finance (50)

Default role focus: `uat_director / uat_finance` · Default requirement refs: `FI* integration; UF-*; UR*` · Phase: `B4`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-UFIN-001` | Activity gross/valid/rev/net comprehension — case 001 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-002` | Activity gross/valid/rev/net comprehension — case 002 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-003` | Activity gross/valid/rev/net comprehension — case 003 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-004` | Activity gross/valid/rev/net comprehension — case 004 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-005` | Activity gross/valid/rev/net comprehension — case 005 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-006` | Activity gross/valid/rev/net comprehension — case 006 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-007` | Activity gross/valid/rev/net comprehension — case 007 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-008` | Activity gross/valid/rev/net comprehension — case 008 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-009` | Activity gross/valid/rev/net comprehension — case 009 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-010` | Activity gross/valid/rev/net comprehension — case 010 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-011` | Current receivables/payables balances — case 011 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-012` | Current receivables/payables balances — case 012 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-013` | Current receivables/payables balances — case 013 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-014` | Current receivables/payables balances — case 014 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-015` | Current receivables/payables balances — case 015 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-016` | Current receivables/payables balances — case 016 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-017` | Current receivables/payables balances — case 017 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-018` | Current receivables/payables balances — case 018 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-019` | Current receivables/payables balances — case 019 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-020` | Current receivables/payables balances — case 020 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-021` | Centre slice + FI17 unavailable behavior — case 021 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-022` | Centre slice + FI17 unavailable behavior — case 022 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-023` | Centre slice + FI17 unavailable behavior — case 023 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-024` | Centre slice + FI17 unavailable behavior — case 024 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-025` | Centre slice + FI17 unavailable behavior — case 025 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-026` | Centre slice + FI17 unavailable behavior — case 026 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-027` | Centre slice + FI17 unavailable behavior — case 027 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-028` | Centre slice + FI17 unavailable behavior — case 028 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-029` | Centre slice + FI17 unavailable behavior — case 029 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-030` | Centre slice + FI17 unavailable behavior — case 030 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-031` | Reports/drill-downs exact populations — case 031 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-032` | Reports/drill-downs exact populations — case 032 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-033` | Reports/drill-downs exact populations — case 033 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-034` | Reports/drill-downs exact populations — case 034 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-035` | Reports/drill-downs exact populations — case 035 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-036` | Reports/drill-downs exact populations — case 036 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-037` | Reports/drill-downs exact populations — case 037 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-038` | Reports/drill-downs exact populations — case 038 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-039` | Reports/drill-downs exact populations — case 039 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-040` | Reports/drill-downs exact populations — case 040 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-041` | Restricted/unavailable envelopes — case 041 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-042` | Restricted/unavailable envelopes — case 042 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-043` | Restricted/unavailable envelopes — case 043 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-044` | Restricted/unavailable envelopes — case 044 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-045` | Restricted/unavailable envelopes — case 045 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-046` | Restricted/unavailable envelopes — case 046 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-047` | UF-DIFF-RP deferred exclusion checks — case 047 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-048` | UF-DIFF-RP deferred exclusion checks — case 048 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-049` | UF-DIFF-RP deferred exclusion checks — case 049 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |
| `UAT-UFIN-050` | UF-DIFF-RP deferred exclusion checks — case 050 | uat_director / uat_finance | FI* integration; UF-*; UR* | TECHNICAL PASS / PENDING HUMAN REVIEW |

### Representative fully specified scenario — `UAT-UFIN-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-UFIN-001` |
| Title | Activity gross/valid/rev/net comprehension — case 001 |
| Module / prefix | Unified finance (`UAT-UFIN`) |
| Phase | B4 |
| Priority | High |
| Role / actor | uat_director / uat_finance |
| Requirement refs | FI* integration; UF-*; UR* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-CENTRE — Centre membership (30)

Default role focus: `uat_director / uat_manager_multi / uat_revoked` · Default requirement refs: `ARC*; D-CF*; C52–C54` · Phase: `B1/B5`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-CENTRE-001` | Membership assign and default centre — case 001 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-002` | Membership assign and default centre — case 002 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-003` | Membership assign and default centre — case 003 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-004` | Membership assign and default centre — case 004 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-005` | Membership assign and default centre — case 005 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-006` | Membership assign and default centre — case 006 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-007` | Membership assign and default centre — case 007 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-008` | Membership assign and default centre — case 008 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-009` | Multi-centre manager scope — case 009 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-010` | Multi-centre manager scope — case 010 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-011` | Multi-centre manager scope — case 011 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-012` | Multi-centre manager scope — case 012 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-013` | Multi-centre manager scope — case 013 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-014` | Multi-centre manager scope — case 014 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-015` | Multi-centre manager scope — case 015 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-016` | Multi-centre manager scope — case 016 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-017` | Revocation effective next request — case 017 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-018` | Revocation effective next request — case 018 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-019` | Revocation effective next request — case 019 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-020` | Revocation effective next request — case 020 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-021` | Revocation effective next request — case 021 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-022` | Revocation effective next request — case 022 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-023` | Revocation effective next request — case 023 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-024` | Revocation effective next request — case 024 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-025` | No-centre / forged selection fail-closed — case 025 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-026` | No-centre / forged selection fail-closed — case 026 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-027` | No-centre / forged selection fail-closed — case 027 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-028` | No-centre / forged selection fail-closed — case 028 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-029` | No-centre / forged selection fail-closed — case 029 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |
| `UAT-CENTRE-030` | No-centre / forged selection fail-closed — case 030 | uat_director / uat_manager_multi / uat_revoked | ARC*; D-CF*; C52–C54 | NOT EXECUTED |

### Representative fully specified scenario — `UAT-CENTRE-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-CENTRE-001` |
| Title | Membership assign and default centre — case 001 |
| Module / prefix | Centre membership (`UAT-CENTRE`) |
| Phase | B1/B5 |
| Priority | High |
| Role / actor | uat_director / uat_manager_multi / uat_revoked |
| Requirement refs | ARC*; D-CF*; C52–C54 |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-UX — Responsive / negatives (20)

Default role focus: `all seeded roles` · Default requirement refs: `UA19–UA25; SEC-SR19; FS*` · Phase: `B5`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-UX-001` | Responsive layout at approved widths — case 001 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-002` | Responsive layout at approved widths — case 002 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-003` | Responsive layout at approved widths — case 003 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-004` | Responsive layout at approved widths — case 004 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-005` | Responsive layout at approved widths — case 005 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-006` | Responsive layout at approved widths — case 006 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-007` | Navigation/readability smoke — case 007 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-008` | Navigation/readability smoke — case 008 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-009` | Navigation/readability smoke — case 009 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-010` | Navigation/readability smoke — case 010 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-011` | Navigation/readability smoke — case 011 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-012` | Navigation/readability smoke — case 012 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-013` | CSRF on state-changing forms — case 013 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-014` | CSRF on state-changing forms — case 014 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-015` | CSRF on state-changing forms — case 015 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-016` | CSRF on state-changing forms — case 016 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-017` | Unauthorized URL and denied download negatives — case 017 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-018` | Unauthorized URL and denied download negatives — case 018 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-019` | Unauthorized URL and denied download negatives — case 019 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |
| `UAT-UX-020` | Unauthorized URL and denied download negatives — case 020 | all seeded roles | UA19–UA25; SEC-SR19; FS* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-UX-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-UX-001` |
| Title | Responsive layout at approved widths — case 001 |
| Module / prefix | Responsive / negatives (`UAT-UX`) |
| Phase | B5 |
| Priority | High |
| Role / actor | all seeded roles |
| Requirement refs | UA19–UA25; SEC-SR19; FS* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

### UAT-E2E — Cross-module journeys (15)

Default role focus: `multi-role scripted` · Default requirement refs: `C19–C48; EX*; FC faculty; UF*` · Phase: `B2–BA`

| Scenario ID | Title | Role | Requirement refs | Status |
| --- | --- | --- | --- | --- |
| `UAT-E2E-001` | Enquiry → admission happy path — case 001 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-002` | Enquiry → admission happy path — case 002 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-003` | Enquiry → admission happy path — case 003 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-004` | Admission → payment → synthetic receipt — case 004 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-005` | Admission → payment → synthetic receipt — case 005 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-006` | Admission → payment → synthetic receipt — case 006 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-007` | Payment → dues → follow-up chain — case 007 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-008` | Payment → dues → follow-up chain — case 008 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-009` | Payment → dues → follow-up chain — case 009 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-010` | Expense draft→approve→pay→reverse journey — case 010 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-011` | Expense draft→approve→pay→reverse journey — case 011 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-012` | Expense draft→approve→pay→reverse journey — case 012 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-013` | Faculty entitlement→payout→reverse journey — case 013 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-014` | Faculty entitlement→payout→reverse journey — case 014 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |
| `UAT-E2E-015` | Unified finance totals after scripted mutations — case 015 | multi-role scripted | C19–C48; EX*; FC faculty; UF* | NOT EXECUTED |

### Representative fully specified scenario — `UAT-E2E-001`

| Field | Content |
| --- | --- |
| Scenario ID | `UAT-E2E-001` |
| Title | Enquiry → admission happy path — case 001 |
| Module / prefix | Cross-module journeys (`UAT-E2E`) |
| Phase | B2–BA |
| Priority | High |
| Role / actor | multi-role scripted |
| Requirement refs | C19–C48; EX*; FC faculty; UF* |
| Preconditions | Isolated UAT settings active (`config.settings.uat`); synthetic seed applied; credentials from `.uat/credentials.local.txt` only; receipt operational issuance False |
| Test data | Seeded centres/users/courses/batches per `P022_UAT_TEST_DATA_SPECIFICATION.md`; amounts labeled non-operational |
| Steps | 1) Login as authorized role 2) Navigate to module entry screen 3) Perform the primary happy-path action for this prefix 4) Observe server response and persisted result 5) Attempt one denied-role or negative control where applicable |
| Expected outcome | Behavior matches approved rule for cited requirement refs; money uses Decimal paths; unauthorized actions denied server-side |
| Evidence | Screenshot + notes under future `docs/verification/p022-b*/` (not captured in P022-A) |
| Status | **NOT EXECUTED** |
| Defect ID | — |

---

## 4. Daily operations scenario outline (not executed)

Derived from `docs/P021_UAT_READINESS_HANDOVER.md` recommended outline. These are **orchestrating** checks spanning prefixes; they do not add to the 565 count.

| Daily-ops ID | Outline | Maps to prefixes | Status |
| --- | --- | --- | --- |
| UAT-DAY-01 | Auth/session/password change smoke | UAT-AUTH | NOT EXECUTED |
| UAT-DAY-02 | Role matrix smoke per module entry points | UAT-AUTH / UX / CENTRE | NOT EXECUTED |
| UAT-DAY-03 | Centre membership + revoke | UAT-CENTRE | NOT EXECUTED |
| UAT-DAY-04 | Enquiry → admission → payments → synthetic receipt reprint | UAT-ENQ/ADM/PAY/RCT/E2E | NOT EXECUTED |
| UAT-DAY-05 | Fee dues / schedule / follow-up happy paths | UAT-DUES/FUP | NOT EXECUTED |
| UAT-DAY-06 | Expense draft → approve → pay → reverse | UAT-EXP | NOT EXECUTED |
| UAT-DAY-07 | Recurring generate (no auto-pay) | UAT-REC | NOT EXECUTED |
| UAT-DAY-08 | Faculty entitlement → payout → reverse | UAT-FCOMP | NOT EXECUTED |
| UAT-DAY-09 | Unified finance totals comprehension (not P&L) | UAT-UFIN/DASH | TECHNICAL PASS / PENDING HUMAN REVIEW |
| UAT-DAY-10 | Negatives: unauthorized URLs, CSRF, denied downloads | UAT-UX/AUTH/CENTRE | NOT EXECUTED |

---

## 5. Mandatory E2E A–AD catalogue (centre/security re-validation)

Source of titles/expectations: P021-B3 acceptance harness (`apps/accounts/tests/test_p021_b3_acceptance.py`). Automated development PASS does **not** equal business UAT PASS. Business status below: **NOT EXECUTED**.

| Scenario ID | Title | Expected outcome | Status |
| --- | --- | --- | --- |
| `UAT-E2E-A` | Authorized centre select accessible | HTTP 200 for member | NOT EXECUTED |
| `UAT-E2E-B` | Unauthorized centre select denied | HTTP 403 for no-membership user | NOT EXECUTED |
| `UAT-E2E-C` | Default centre membership readable | Default flag / membership OK | NOT EXECUTED |
| `UAT-E2E-D` | Set-default denied for unauthorized | 403/404 | NOT EXECUTED |
| `UAT-E2E-E` | No-membership fail-closed centre IDs | Authorized centre set empty | NOT EXECUTED |
| `UAT-E2E-F` | Finance ALL_AUTHORIZED scope mode | CentreScopeMode.ALL_AUTHORIZED | NOT EXECUTED |
| `UAT-E2E-G` | Director ORG_WIDE scope mode | CentreScopeMode.ORG_WIDE | NOT EXECUTED |
| `UAT-E2E-H` | Forged centre selection ignored for metrics | Cross-centre amount None/denied | NOT EXECUTED |
| `UAT-E2E-I` | Membership revocation removes access | can_access_centre False after revoke | NOT EXECUTED |
| `UAT-E2E-J` | Stale session centre preference cleared | Resolved centre ≠ revoked/forged | NOT EXECUTED |
| `UAT-E2E-K` | Stale form post fail-closed | Unauthorized mutate 404 | NOT EXECUTED |
| `UAT-E2E-L` | Unauthorized expense detail | 404 | NOT EXECUTED |
| `UAT-E2E-M` | Unauthorized expense approve | 404 | NOT EXECUTED |
| `UAT-E2E-N` | Unauthorized expense payment create | 404 | NOT EXECUTED |
| `UAT-E2E-O` | Unauthorized recurring detail | 404 | NOT EXECUTED |
| `UAT-E2E-P` | Unauthorized FC metric centre slice | UF-FC metric None/unavailable | NOT EXECUTED |
| `UAT-E2E-Q` | Unauthorized FC approve blocked by scope | can_access_centre False | NOT EXECUTED |
| `UAT-E2E-R` | Unauthorized FC payout scope | UF-FC metric None/unavailable | NOT EXECUTED |
| `UAT-E2E-S` | Domain restrict for counsellor UF | MetricAvailability.RESTRICTED | NOT EXECUTED |
| `UAT-E2E-T` | Legacy student Centre slice unavailable | UF-STU UNAVAILABLE (FI17) | NOT EXECUTED |
| `UAT-E2E-U` | Incompatible combined student attribution | student_centre_attributable False | NOT EXECUTED |
| `UAT-E2E-V` | Dashboard centre isolation | unified_selected_centre_id denied | NOT EXECUTED |
| `UAT-E2E-W` | Report centre isolation | Cross-centre UF-EXP amount None | NOT EXECUTED |
| `UAT-E2E-X` | Exact drill-down for authorized centre | Amount matches fixture expectation | NOT EXECUTED |
| `UAT-E2E-Y` | Attachment/object centre isolation | Unauthorized detail 404 | NOT EXECUTED |
| `UAT-E2E-Z` | Search remains centre-scoped | List 200 without leakage | NOT EXECUTED |
| `UAT-E2E-AA` | Centre rename preserved | Name update visible | NOT EXECUTED |
| `UAT-E2E-AB` | Genuine zero vs unavailable | Empty centre returns zero amount where applicable | NOT EXECUTED |
| `UAT-E2E-AC` | Mutations reconcile without orphan growth | Expense count unchanged after denied attempts | NOT EXECUTED |
| `UAT-E2E-AD` | Authorized workflow metric reconciles | UF-OUT-VALID matches fixture total | NOT EXECUTED |

---

## 6. B1–B5 preparation mapping (no execution claimed)

| Phase | Preparation (planning only) | Prefixes ready to execute after C112 | Execution status |
| --- | --- | --- | --- |
| **P022-A** | Docs, UA01–UA30, isolated env, seed/reset commands, this catalogue | — | Planning / env smoke placeholders only |
| **P022-B1** | Fresh seed; ops role briefing; centre fixtures confirmed | AUTH, DASH (ops), ENQ, COURSE, FAC, BATCH, CENTRE (partial) | **TECHNICAL EXECUTION COMPLETE (C113); HUMAN REVIEW PENDING** |
| **P022-B2** | Student finance briefing; MOT operational remains False; schedule activation fail-closed understood | ADM, PAY, RCT, DUES, FUP, E2E (partial), E2E A–AD as needed | **TECHNICAL EXECUTION COMPLETE (C114); HUMAN REVIEW PENDING** |
| **P022-B3** | Expense/FC owners scheduled; EX20 separation briefing | EXP, REC, FCOMP | **TECHNICAL EXECUTION COMPLETE (C115); HUMAN REVIEW PENDING** |
| **P022-B4** | Seeded finance history from B2/B3; UF-DIFF-RP exclusion briefed | UFIN, DASH (UF), remaining E2E finance | **TECHNICAL EXECUTION COMPLETE (C116); HUMAN REVIEW PENDING** |
| **P022-B5** | Viewport checklist; CSRF/download negatives | UX, remaining CENTRE/AUTH negatives | **TECHNICAL EXECUTION COMPLETE (C117); HUMAN REVIEW PENDING** |
| **P022-BA** | Defect disposition; reconciliation sample; sign-off template | All 565 + overlays | **TECHNICAL CONSOLIDATION COMPLETE (C118); HUMAN REVIEW PENDING** |

Entry to B1 requires P022-A acceptance (**C112** — pending). This catalogue alone does **not** start B1.

---

## 7. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**NO SCENARIO MARKED PASS IN P022-A.**  
**PRODUCTION NOT AUTHORIZED.**
