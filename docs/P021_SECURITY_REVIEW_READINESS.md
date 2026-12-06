# P021 Security Review Readiness (read-only)

**Status:** Handoff note from P020-BA / C96. **Superseded for architecture detail by P021-A (C97–C98)** specs and `docs/verification/p021-a/`.

**P021-A complete (audit only). P021 security acceptance (BA) not claimed. Remediation not started.**

## Current architecture snapshot (confirmed in code)

### Authentication

- Django session authentication; custom `accounts.User` (`AUTH_USER_MODEL`).
- Login/logout via Django auth URLs; CSRF on POSTs.
- Premium login UI (P006) does not alter backend auth.

### Roles and permissions

- Roles: Director, Admin, Manager, Counsellor, FINANCE (and others present on `User.Role`).
- Helpers in `common.permissions` and domain-specific helpers (enquiry, fee dues, expenses, faculty compensation, unified finance auth context).
- Unified finance uses **OR of existing domain permissions** — no new role bits added in P020.
- `is_staff` / superuser are staff-administration concepts; financial reporting must not treat them as silent bypasses for audit of money changes.

### Centre membership

- `UserCentreMembership` with assign/revoke services.
- Authorized Centre lists drive scope; unauthorized selection fails closed.
- Revocation re-evaluated on request (no sticky org-wide fallback).

### Object-level authorization

- Source detail / receipt print / attachment download remain separately authorized from aggregate report viewing where specified.
- Direct URL access must re-check permissions (server-side).

### Financial controls (confirmed behavior)

- Expense / faculty self-approval restrictions per approved matrices.
- Payment / expense / faculty payout reversals restricted to approved roles with reason metadata.
- Official receipts: issuance gated by `RECEIPT_ISSUANCE_ENABLED`, external register verification, VOID readiness; synthetic only under explicit test override.
- Financial rows treat reversals as lifecycle transitions preserving original identity/amount/date.

### Session / CSRF / production settings

- CSRF middleware required on state-changing forms.
- Production settings module exists for Render; secrets via environment (`.env` untracked).
- WhiteNoise / Gunicorn / Render blueprint present; not redeployed by P020.

### Sensitive data handling

- Student/employee/payment confidentiality rules in project security guidance.
- List views should select needed columns only; avoid logging full mobiles / payment payloads.
- Restricted metric envelopes must not leak amounts via HTML/JSON/charts/counts.

### Audit / immutability

- Dedicated `audit` app remains stub; enquiry writes historically not fully audited.
- Snapshot / PROTECT patterns exist in fee/payment areas; DB-level immutability hardening previously noted for P021.
- Known risks: raw SQL or `QuerySet.update` bypasses of model save hooks; concurrent financial operations under PostgreSQL need review.

### Reporting leakage risks (for P021)

- Combined metrics under partial domain authorization.
- Chart series converting unavailable → zero.
- Pagination counts including unauthorized rows.
- Error messages / debug disclosing identifiers.
- Centre option lists leaking unauthorized Centres.

### Attachments / storage

- Expense attachments use Django storage; durable private production storage remains a production blocker.

### Dependencies / secrets

- Dependency CVE review and production secrets rotation/process are proposed P021 checks (not executed here).

## Confirmed findings vs proposed checks

| Item | Type |
| --- | --- |
| P020 reporting uses existing domain permissions only | Confirmed |
| FI17 Centre student metrics unavailable | Confirmed |
| Issuance defaults fail-closed in base settings | Confirmed |
| Audit app stub / incomplete enquiry audit | Confirmed gap (pre-existing) |
| PostgreSQL concurrency / EXPLAIN | Proposed P021 / infra verification |
| Durable private storage | Proposed production blocker |
| Dependency CVE scan | Proposed P021 check |
| Secrets management operational review | Proposed P021 check |
| Object-level receipt/attachment URL matrix re-test | Proposed P021 check |
| `QuerySet.update` / raw SQL inventory | Proposed P021 check |

## Explicit non-claims

- This document does **not** accept P021.
- This document does **not** authorize production deployment.
- No security finding remediation was implemented under P020-BA beyond in-scope P020 defect corrections.
