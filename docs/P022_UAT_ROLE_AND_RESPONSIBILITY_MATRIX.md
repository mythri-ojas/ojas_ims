# P022 UAT Role and Responsibility Matrix

**Phase:** P022-A  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Scope](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md) · [Defect Process](P022_UAT_DEFECT_MANAGEMENT_PROCESS.md)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Application roles (system under test)

Defined on `accounts.User.Role` (do not invent new roles in UAT):

| Role | Typical UAT user | Notes |
| --- | --- | --- |
| Director | `uat_director` | Org-wide; approvals; centre assign |
| Administrator | `uat_admin` | Staff administration |
| Manager | `uat_manager`, `uat_manager_multi` | Centre-scoped ops |
| Finance | `uat_finance` | Payments / finance workflows |
| Counsellor | `uat_counsellor`, `uat_counsellor_a` | Enquiry-centric |
| Coordinator | _(create if scenario needs)_ | Existing role; not in base seed |
| Receptionist | _(create if scenario needs)_ | Existing role; not in base seed |

Negative accounts: `uat_no_centre`, `uat_inactive`, `uat_revoked`.

Server-side permission helpers in `common.permissions` remain authoritative. UI hide ≠ authorization.

---

## 2. Programme roles (people)

| Programme role | Responsibilities | Must not |
| --- | --- | --- |
| **Business UAT Lead** | Scenario prioritization; sign-off readiness; defect severity agree | Authorize production deploy |
| **Module Business Owner** | Accept/reject module results for owned domain | Change financial rules ad hoc |
| **UAT Executor** | Run scenarios; capture evidence; log defects | Use Neon / production; commit credentials |
| **Engineering Support** | Fix in-scope defects; keep isolation guards; advise on expected behavior | Expand permissions beyond matrix; enable live MOT |
| **Security Reviewer** | Confirm negative authZ/CSRF/file cases | Treat deferred MFA as open product defect |
| **Director (business)** | Final business sign-off (P022-BA / PB-09) | Imply infra PB clearance |

---

## 3. RACI (programme)

| Activity | Business Lead | Executor | Engineering | Director |
| --- | --- | --- | --- | --- |
| P022-A planning docs | A | C | R | I |
| Environment smoke | C | R | A | I |
| B1–B5 scenario execution | A | R | C | I |
| Defect triage | A | R | R | C |
| Financial reconciliation checks | A | R | C | I |
| Business sign-off (template) | C | C | I | A |
| Production deploy authorization | I | I | C | A (separate PB-10) |

R = Responsible, A = Accountable, C = Consulted, I = Informed.

---

## 4. Application access expectations (smoke-level)

Exact allow/deny matrices live in accepted module specs and P021 authorization tests. For UAT planning:

| Area | Director | Admin | Manager | Finance | Counsellor | No centre / revoked |
| --- | --- | --- | --- | --- | --- | --- |
| Login (active user) | Y | Y | Y | Y | Y | N if inactive/revoked path |
| Enquiry manage | Y* | Y* | Y* | N† | Y* | N / limited |
| Record payment | Y* | Y* | per matrix | Y* | N | N |
| Expense approve/pay | per matrix | per matrix | per matrix | per matrix | N | N |
| Unified finance reports | Y* | per matrix | per matrix | per matrix | N | N |
| Centre assign/revoke | Y* | per matrix | N | N | N | N |
| Private file download | authZ object scope | authZ | authZ | authZ | authZ | Deny cross-scope |

\* Subject to centre membership and helper checks.  
† Unless a specific accepted helper grants read-only — do not assume; verify against code/tests.

UAT executors must attempt **denied** paths for each module wave (UA17 / UA19).

---

## 5. Centre isolation responsibilities

| Actor | Duty |
| --- | --- |
| Executor | Use `uat_manager_multi`, single-centre, revoked, and no-centre accounts |
| Engineering | Preserve Centre filters; no UAT “fix” that widens scope |
| Business Lead | Treat cross-centre leakage as Critical/High (security/finance) |

---

## 6. Credential handling

| Rule | Detail |
| --- | --- |
| Storage | `.uat/credentials.local.txt` only |
| Sharing | Local authorized testers only; do not commit, ticket-paste, or chat-paste passwords |
| Rotation | Re-seed regenerates passwords |
| Production | Synthetic passwords never reused in production |

---

## 7. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**
