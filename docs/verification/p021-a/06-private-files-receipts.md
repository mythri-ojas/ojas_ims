# 06 — Private Files & Receipts

## Attachments

- Storage: `FileSystemStorage` at `MEDIA_ROOT/private`, `base_url=None`.
- Limits: PDF/JPEG/PNG/WebP, 5MB, max 10 files.
- Download: `@login_required` + `get_scoped_expenses` object binding.
- Durable private object storage: **production blocker** (**F-FILE-01**).
- Consider aligning Cache-Control with receipts (**F-FILE-02**).

## Receipts

- View vs print/PDF role split.
- PDF: `Content-Disposition` attachment + `Cache-Control: private, no-store`.
- Live MOT issuance not activated; external register pending.
