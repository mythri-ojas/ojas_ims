# P021-B5 — Private Storage Architecture

## Local / test

- Backend: Django `FileSystemStorage`.
- Location: `MEDIA_ROOT/private` (isolated under media root, not static).
- `base_url=None` preserved for migration stability; `.url` overridden to raise `ValueError`.
- Delivery exclusively via authorized views (`confidential_file_response`).

## Public vs private

| Class | Examples |
| --- | --- |
| Public | Company logo, CSS, JS, fonts, branding static assets |
| Private | Expense attachments, payment proofs, reimbursement docs, generated receipts (HTML/PDF responses) |

## Production readiness

See `P021_B5_PRODUCTION_STORAGE_READINESS.md`. Durable private object storage is **not** provisioned in this phase.
