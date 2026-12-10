# P021-B5 — Receipt Delivery Security Review

## Controls verified

- HTML / print / PDF GET routes apply `Cache-Control: private, no-store` and nosniff.
- PDF `Content-Disposition` uses sanitized filename (`safe_content_disposition_filename`).
- Print/PDF require `can_print_receipts` (Director/Admin/Finance).
- Reprint does not allocate MOT / create receipts / mutate payments.
- VOID after approved reversal: same MOT; VOID filename; HTML VOID marker; snapshot preserved.
- Issuance gates preserved (defaults ISSUANCE False / EXTERNAL False / SYNTHETIC False outside intentional test overrides).
- GET delivery cannot enable issuance or allocate MOT.

## Residual limitations

- Previously downloaded PDFs cannot be remotely recalled.
- `no-store` does not erase local copies or screenshots.
