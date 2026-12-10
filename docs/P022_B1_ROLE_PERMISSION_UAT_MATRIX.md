# P022-B1 Role Permission UAT Matrix

**Phase:** P022-B1 / B1A  
**Baseline HEAD:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Source of truth:** `accounts.User.Role` + `common.permissions`  
**Human review:** **PENDING HUMAN REVIEW**  
**Production:** **NOT AUTHORIZED**

Seven application roles (no invented roles):

| Role value | Label |
| --- | --- |
| `DIRECTOR` | Director |
| `ADMIN` | Administrator |
| `MANAGER` | Manager |
| `FINANCE` | Finance |
| `COUNSELLOR` | Counsellor |
| `COORDINATOR` | Coordinator |
| `RECEPTIONIST` | Receptionist |

Evidence: `UAT-AUTH-020` (seven roles present).

Legend: **Y** = permitted by helper; **N** = denied; **\*** = subject to centre membership / object scope where applicable.

---

## 1. Institute operations access matrix

| Capability | Director | Admin | Manager | Finance | Counsellor | Coordinator | Receptionist |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Login (active) | Y | Y | Y | Y | Y | Y | Y |
| Operations dashboard (`can_access_operations_dashboard`) | Y* | Y* | Y* | Y* | Y* | Y* | Y* |
| View enquiries | Y | Y | Y | Y | Y | Y | Y |
| Manage enquiries | Y | Y | Y | **N** | Y | Y | Y |
| Convert enquiries | Y | Y | Y | N | N | N | N |
| View courses | Y | Y | Y | Y | Y | Y | Y |
| Manage courses | Y | Y | Y | **N** | Y | Y | Y |
| Manage course fees | Y | Y | N | N | N | N | N |
| View faculty | Y | Y | Y | Y | Y | Y | Y |
| Manage faculty | Y | Y | Y | N | N | Y | N |
| View batches | Y | Y | Y | Y | Y | Y | Y |
| Manage batches | Y | Y | Y | N | N | Y | N |
| Cancel batches | Y | Y | Y | N | N | N | N |
| View admissions | Y | Y | Y | Y | Y | Y | Y |
| Manage admissions | Y | Y | Y | N | N | Y | N |
| Cancel admissions | **Y** | N | N | N | N | N | N |
| Collect payments | Y | Y | N | Y | N | N | N |
| Offer initial payment on create | Y | Y | N | N | N | N | N |

Helpers: `can_view_*` / `can_manage_*` / `can_cancel_admissions` / `can_collect_payments` / `can_offer_initial_payment` in `common/permissions.py`.

---

## 2. B1 negative / positive technical samples

| Scenario | Role | Expected | Technical |
| --- | --- | --- | --- |
| UAT-AUTH-021 / UAT-ENQ-030 | FINANCE | Enquiry create 403 | PASS |
| UAT-COURSE-015 | FINANCE | Course create 403 | PASS |
| UAT-ENQ-001 | COUNSELLOR | Enquiry create form 200 | PASS |
| UAT-ADM-028 | MANAGER | Admission cancel POST 403 | PASS |
| UAT-ADM-027 | DIRECTOR | Admission cancel unpaid OK | PASS |
| UAT-AUTH-010 | COUNSELLOR | Dashboard 200 | PASS |

---

## 3. Programme note

UI hide is not authorization. UAT executors must re-check denied URLs during human review (IO29 / IO31 / IO40).

**HUMAN BUSINESS REVIEW PENDING.**  
**PRODUCTION NOT AUTHORIZED.**
