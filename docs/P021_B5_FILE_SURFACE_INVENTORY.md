# P021-B5 — File Surface Inventory

| Surface | Model / asset | Storage | Upload | Download | AuthZ | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Expense invoice / bill / other | `ExpenseAttachment` | `private_expense_storage` under `MEDIA_ROOT/private` | `expense_attachment_upload` (POST) | `expense_attachment_download` | `can_view_expenses` + Centre-scoped expense + active attachment | Soft-remove draft-only |
| Payment proof | `ExpenseAttachment` `PAYMENT_PROOF` | same | same | same | same | Required for ORG_ALREADY_PAID retrospective pay |
| Employee reimbursement evidence | same | same | same | same | same | Upload ≠ org payment |
| Official receipt HTML | `Receipt` snapshots | N/A (DB) | N/A | `receipt_detail` | `can_view_receipts` | Confidential headers |
| Official receipt print | same | N/A | N/A | `receipt_print` | `can_print_receipts` | Director/Admin/Finance |
| Official receipt PDF | generated in-memory | not persisted publicly | N/A | `receipt_pdf` | `can_print_receipts` | ReportLab A5 |
| Django admin file fields | ExpenseAttachment admin | private storage | admin (staff + finance view helpers) | admin | B2 finance admin hardening | No public URL |
| Public branding / CSS / JS | static | WhiteNoise / staticfiles | N/A | static | public | Not financial evidence |
| Faculty payout proof | — | — | — | — | — | Deferred (not implemented) |

**Direct media serving:** no `MEDIA_URL` route in `config/urls.py`.
