# Faculty Compensation Security & Permission Matrix (P019-A)

**Status:** B1 agreement endpoints **implemented (C69)**. Entitlement/payout endpoints still future.
**Parent:** `docs/FACULTY_COMPENSATION_SPECIFICATION.md` (C68 / C69)

Accountant in wording maps to existing `User.Role.FINANCE`.

---

## 1. Role matrix (proposed)

| Capability | Director | Admin | Manager | Accountant (FINANCE) | Counsellor | Coordinator | Receptionist | Faculty catalogue manage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| View agreements (scoped) | Yes | Yes | Yes | Yes | No | No | No | No (unless also finance role) |
| Manage agreements | Yes | Yes | Yes | No | No | No | No | No |
| Create/edit draft entitlements | Yes | Yes | Yes | Yes | No | No | No | No |
| Submit entitlements | Yes | Yes | Yes | Yes | No | No | No | No |
| Approve / reject entitlements | Yes | Yes | No | No | No | No | No | No |
| Record payouts | Yes | Yes | No | Yes | No | No | No | No |
| Reverse payouts | Yes | No | No | No | No | No | No | No |
| View payout register/reports | Yes | Yes | Yes | Yes | No | No | No | No |
| Download payout proofs | Yes | Yes | Yes* | Yes | No | No | No | No |

\*Manager view of proofs: **D-P019-09** recommendation = Yes when Centre-authorized (read-only).

`can_manage_faculty` (Admin/Manager/Coordinator/Director) does **not** grant compensation mutation rights.

---

## 2. Centre authorization

| Rule | Policy |
| --- | --- |
| Scope source | Reuse `UserCentreMembership` + CF helpers |
| Director | Org-wide per accepted CF policy |
| Admin / Manager / Accountant | Authorized Centres only |
| Stale Centre selection | Rejected |
| Filter spoofing | Scope applied before queryset / aggregation / pagination |
| Revocation | Subsequent access denied unless historical-access policy explicitly grants (align with CF expense behavior; **D-P019-10**) |

Do not apply Expense Centre scope to unrelated student finance rows. Faculty compensation rows carry their own `centre` FK.

---

## 3. Endpoint hardening (future implementation)

- `@login_required` + explicit compensation permission helpers (new helpers in `common.permissions`)
- CSRF on all state-changing forms
- POST-only for submit/approve/reject/pay/reverse
- Server-side validation of amounts, modes, references, dates
- Actor fields set from `request.user` only
- Idempotency keys for payout posting
- Safe redirects; output escaping in templates
- Private attachment storage; no public media URL leakage
- Django admin: read-only or locked for financial fields (mirror expense admin posture)

---

## 4. IDOR and isolation

- Entitlement/payout detail by opaque id must re-check Centre + role
- Cross-centre direct URL denial
- Unauthorized role → 403 (not empty zero aggregates for forbidden metrics)
- Attachment download isolation by centre + role

---

## 5. Known limitations (document, do not claim solved)

| Topic | Status |
| --- | --- |
| B19 / P021 immutability | Application freeze only; raw SQL / `QuerySet.update` bypass remains |
| Object storage | Production durable private storage not configured |
| Faculty as login user | Not in R1; payouts address `Faculty` catalogue identity |
| PostgreSQL concurrency proofs | Pending isolated PG environment |

---

## 6. Relation to existing matrices

| Module | Interaction |
| --- | --- |
| Expense matrix | Orthogonal; no shared mutation paths |
| Faculty master | Catalogue only |
| Student payments | Read-only share base; no payout via Collect Payment |
| Fee Dues | Unchanged |
