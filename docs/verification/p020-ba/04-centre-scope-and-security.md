# 04 — Centre Scope and Security

## Centre scope

| Case | Result |
| --- | --- |
| Organization-wide authorized reporting | PASS |
| Single authorized Centre | PASS (A/B amounts) |
| All authorized Centres / comparison | PASS when gated correctly |
| ORG_WIDE comparison without explicit multi-centre selection | Gated (unavailable) |
| Unauthorized Centre selection | Fail-closed (`centre_denied`) |
| No membership / revoked membership | Fail-closed |
| FI17 Centre student collections/receivables | UNAVAILABLE (correct) |

## Authorization

| Role | Unified reports / finance overview |
| --- | --- |
| Director | Allowed |
| Admin | Allowed (domain OR) |
| Manager | Allowed within membership |
| FINANCE | Allowed |
| Counsellor | Student domain only; expense/FC restricted; no fabricated outflows |
| Anonymous | Redirect / no access |
| `is_staff` alone | Does not grant finance reporting |

Independent domain permissions preserved (no expansion). Receipt printing remains separately authorized.

## Restricted leakage

- No "Net Profit" / bank balance labels in report HTML.
- Restricted domains return RESTRICTED availability without amounts.
- Combined metrics do not invent partial totals when components are restricted.
- Membership revocation re-evaluated on subsequent requests (no org-wide fallback).

## Availability

| Case | Behavior |
| --- | --- |
| Genuine zero (empty authorized Centre) | AVAILABLE amount 0 |
| Unavailable FI17 | amount None / UNAVAILABLE |
| Deferred UF-DIFF-RP | DEFERRED |
| Restricted counsellor FC/expense | RESTRICTED |
