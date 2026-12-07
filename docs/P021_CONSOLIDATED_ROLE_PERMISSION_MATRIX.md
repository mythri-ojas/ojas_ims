# P021 Consolidated Role Permission Matrix

**Date:** 7 December 2026

Roles: Director, Admin, Manager, Counsellor, FINANCE (Accountant).

Authoritative detail remains in `docs/P021_ROLE_PERMISSION_MATRIX.md` and `docs/P021_B2_ROLE_ACTION_PERMISSION_MATRIX.md` / B3 Centre matrix / B5 file matrix.

BA regression samples:
- Director/Admin/FINANCE: dashboard, expenses, unified reports, attachments (with Centre)
- Counsellor: enquiry OK; expenses/receipt PDF denied
- Manager: Centre-scoped expense attachment; revoke removes access
- Staff without business role: not expanded
- Superuser: staff administration; financial business rules not bypassed via BA feature work

No permission expansion in P021-BA.
