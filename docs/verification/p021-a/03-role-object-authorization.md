# 03 — Role & Object Authorization

See `docs/P021_ROLE_PERMISSION_MATRIX.md`.

## Verified

- Domain helpers in `common/permissions.py` for enquiry through faculty compensation.
- Admissions views use `@role_required(can_view_admissions)` (guidelines text partially stale).
- Unified finance uses OR of existing domain permissions (no P020 expansion).

## Findings

- **F-AUTHZ-01:** Dashboard `@login_required` only.
- **F-ADM-01:** Admin `is_staff` bypasses business matrices.
- **F-OBJ-01:** Continue IDOR review; attachment remove resolves `Expense` before edit check.
