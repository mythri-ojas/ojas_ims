# P019 Faculty Compensation — Readiness Note

**Updated:** P019-B1/B1A / **C69–C70** configuration accepted. **P019-B2 not started.**

## Boundaries (EX20 / FC01)

Faculty compensation remains separate from ordinary Expense Management. Do not post faculty payouts as `Expense` / `ExpensePayment`.

## Status

| Item | Status |
| --- | --- |
| Architecture C68 | Complete |
| Configuration master B1 | **Accepted** (`finance.0019`) |
| Entitlements B2 | Not started |
| Approval B3 | Not started |
| Payouts B4 | Not started |
| Schema | `FacultyCompensationAgreement` + sequence + change history |

## B2 integration contract

- Read ACTIVE agreements via `resolve_applicable_agreement(faculty_id, course_id, centre_id, on_date)`.
- Snapshot scheme/rate onto entitlements; do not mutate historical agreements when calculating.
- Batch-scoped agreements may be added later; B1 uniqueness is faculty+course+centre (+ date overlap).
- Do not generate obligations from DRAFT/CANCELLED/SUPERSEDED rows.

## Duplicate-count risks

1. Faculty payout posted both as Expense and FacultyCompensation.
2. Dashboard expense payments including faculty.
3. Recurring expense templates used for salary.

## Next step

Await explicit **P019-B2** authorization before entitlement models/services.
