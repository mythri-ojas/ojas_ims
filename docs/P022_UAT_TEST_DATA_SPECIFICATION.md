# P022 UAT Test Data Specification

**Phase:** P022-A  
**Builder:** `apps/core/uat_fixtures.py`  
**Commands:** `seed_uat_synthetic` / `reset_uat_synthetic` / `cleanup_uat_artifacts`  
**Related:** [Environment Guide](P022_UAT_ENVIRONMENT_SETUP_GUIDE.md) · [Master Plan](P022_UAT_MASTER_PLAN.md)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Principles

1. Data is **synthetic** and disposable under `.uat/` only.  
2. Amounts are **not operational pricing**; remarks/notes use `SYNTHETIC UAT FEE — NOT OPERATIONAL PRICING`.  
3. Seed/reset/cleanup are fail-closed via `common.uat_safety`.  
4. No production student/employee/payment records.  
5. Credentials exist only in `.uat/credentials.local.txt` (gitignored).  
6. Username prefix: `uat_`.

---

## 2. Users (roles)

| Username | Role | Intent |
| --- | --- | --- |
| `uat_director` | Director (staff) | Org-wide / approval paths |
| `uat_admin` | Administrator (staff) | Admin operations |
| `uat_manager` | Manager (staff) | Centre A default ops |
| `uat_counsellor` | Counsellor | Enquiry ownership Centre A |
| `uat_finance` | Finance (staff) | Payments / finance ops Centre A |
| `uat_manager_multi` | Manager (staff) | Centres A + B |
| `uat_counsellor_a` | Counsellor | Single-centre A |
| `uat_no_centre` | Counsellor | Negative: no membership |
| `uat_inactive` | Counsellor (inactive) | Negative: cannot login |
| `uat_revoked` | Counsellor | Membership revoked on B |

Temporary passwords are generated at seed time and written only to the credentials file.

---

## 3. Centres

| Code | Name | Active | Use |
| --- | --- | --- | --- |
| UATA | UAT Centre A | Yes | Primary |
| UATB | UAT Centre B | Yes | Multi-centre / revoke |
| UATC | UAT Centre C — inactive | No | Inactive centre negative |

Memberships: director/admin patterns via assign helpers; multi-centre on A+B; revoked membership on B for `uat_revoked`.

---

## 4. Courses

| Code | Name | Standard fee (synthetic) | Active |
| --- | --- | ---: | --- |
| MO | UAT MS Office | 8500.00 | Yes |
| SE | UAT Spoken English | 7500.00 | Yes |
| SP | UAT Spanish | 12000.00 | Yes |
| CP | UAT C Programming | 9000.00 | Yes |
| PA | UAT Python with AI | 18000.00 | Yes |
| JA | UAT Java with AI | 18500.00 | Yes |
| DA | UAT Data Analytics | 22000.00 | Yes |
| PF | UAT Python Full Stack | 25000.00 | Yes |
| JF | UAT Java Full Stack | 25500.00 | Yes |
| LT | UAT Legacy Typing | 3000.00 | No |

---

## 5. Faculty

| Key | Name | Type | Active | Notes |
| --- | --- | --- | --- | --- |
| active | UAT Faculty Active | Full-time | Yes | Linked to subset of courses |
| multi | UAT Faculty Multi | Visiting | Yes | Linked to active courses |
| inactive | UAT Faculty Inactive | Part-time | No | Negative |

Mobiles are synthetic (`900011100x`).

---

## 6. Batches (relative to seed reference date)

| Key | Course | Status | Capacity intent |
| --- | --- | --- | --- |
| scheduled | PA | SCHEDULED | Future |
| ongoing | PF | ONGOING | Primary admissions |
| completed | MO | COMPLETED | Historical (no new enrol) |
| cancelled | SE | CANCELLED | Negative |
| full | JA | ONGOING | Capacity = 1 (filled) |
| settlement | MO | ONGOING | Settled-student home batch |

---

## 7. Enquiries

| Candidate | Mobile | Status | Follow-up |
| --- | --- | --- | --- |
| UAT Candidate New | 9000222001 | NEW | +1 day |
| UAT Candidate Interested | 9000222002 | INTERESTED | +2 days |
| UAT Candidate Followup | 9000222003 | FOLLOW_UP | same day |
| UAT Candidate Overdue | 9000222004 | FOLLOW_UP | −3 days |
| UAT Candidate Converted | 9000222005 | CONVERTED | none |

Converted enquiry alone is **not** an admission.

---

## 8. Admissions & payments

| Key | Student | Agreed fee | Payments |
| --- | --- | ---: | --- |
| unpaid | UAT Student Unpaid | 25000.00 | none |
| partial | UAT Student Partial | 25000.00 | 10000.00 UPI POSTED |
| settled | UAT Student Settled | 8500.00 | 8500.00 CASH POSTED |
| capacity | UAT Student Capacity | 18500.00 | fills capacity batch |

Idempotency keys: `uat-partial-10000`, `uat-settled-8500`.

---

## 9. Expense categories & sample expense

Categories: UAT Rent/Electricity/Internet/Office Supplies/Maintenance/Marketing/Other (`UATR`…`UATX`).

Sample: **UAT Rent Draft** — draft expense 15000.00 on Centre A (ORG_OBLIGATION), vendor “UAT Synthetic Landlord”.

Private attachment samples are created under disposable media for download authorization checks.

---

## 10. Data not seeded (create during scenario execution)

| Area | Reason |
| --- | --- |
| Full dues schedule ACTIVE activation | Operational activation fail-closed / deferred to controlled scenarios |
| Live MOT numbers | Issuance disabled; synthetic path only when scenario requires |
| Complete faculty payout chain | May be extended in B3 scenarios beyond base seed |
| Unified finance large populations | Prior phase harness populations are evidence, not UAT seed |
| Production-like PII volume | Keep minimal identifiable synthetic set |

Testers may create additional rows **inside the disposable DB** during B1–B5; reset restores the baseline seed contract.

---

## 11. Reset & cleanup contract

| Operation | Effect |
| --- | --- |
| `reset_uat_synthetic` | Deletes synthetic business rows (expenses, receipts, payments, admissions, enquiries, batches, faculty, UAT courses/categories, UAT centres/memberships, `uat_*` users); clears private media files under disposable root; **keeps schema** |
| `cleanup_uat_artifacts` | Removes disposable media/credentials; optional DB file delete |
| Forbidden | Dropping production schema; touching Neon; deleting project `media/` or `db.sqlite3` |

---

## 12. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**  
**SYNTHETIC FEES ARE NOT OPERATIONAL PRICING.**
