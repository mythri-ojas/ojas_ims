# Faculty Compensation Reporting Specification (P019-B5)

**Status:** **ACCEPTED (C77–C78)** with B5A.  
**Parent:** `docs/FACULTY_COMPENSATION_SPECIFICATION.md` (C68), payment rules in `FACULTY_PAYMENT_SPECIFICATION.md`.  
**Schema:** No new migration (remains `finance.0022`).  
**Service:** `apps/finance/faculty_compensation_reports.py`  
**UI:** `/finance/faculty-compensation/reports/`, `/finance/faculty-compensation/outstanding/`

## Scope

Read-only advanced register enhancements and financial reports for Faculty Compensation. No new payout types, payroll, tax, bank execution, exports, or P020 combined P&amp;L.

## Adopted reporting decisions (FR01–FR30 → C77)

See Decision Log **C77**. Highlights:

- Reports live inside Faculty Compensation; default period This Month; IST; Indian FY Apr–Mar.
- Centre authorization before aggregation; All Centres = authorized only.
- Obligations vs valid payouts vs gross vs reversal adjustments are distinct.
- Current outstanding explicitly labelled with as-of IST date.
- Historical as-of outstanding **deferred**.
- Batch contribution (FC16) labelled **not net profit**; requires student payment view permission; unavailable ≠ zero.
- EX20 preserved; GET never mutates finance.
- Exports and combined institute P&L deferred (FR29–FR30 / FC20–FC21 / P020).
- Operations Dashboard strip delivered in P019-B6 (C79–C80) via `faculty_compensation_dashboard.py` reusing these helpers.

## Permissions

View reports: same roles as entitlement view (Director, Admin, Manager, FINANCE) via `can_view_faculty_compensation_reports`. Counsellor denied. Batch contribution additionally requires `can_view_payment_details`.

## Navigation

Configurations · Entitlements · Payouts · Outstanding · Reports.

## Limitations

- Historical as-of outstanding not reconstructable from current history snapshots → deferred.
- PostgreSQL concurrency / EXPLAIN pending.
- Durable object storage / live MOT / fee activation remain production blockers.
- P019-B6/B6A dashboard strip ACCEPTED (C79–C80); P019-BA / P020 not started.
