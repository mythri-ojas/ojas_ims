# P021-B5 — Private File Security Specification

**Decisions:** C107 / C108  
**Baseline:** P021-B4A `2cbd004…`  
**Schema:** unchanged (`finance.0023`)

## Requirements (FS01–FS48)

Adopted where compatible with approved P018 attachment policy (D-P018-19/20) and P016 receipt rules.

| ID | Requirement | Status |
| --- | --- | --- |
| FS01–FS09 | Private storage + authN/Z + object/Centre denial | Verified |
| FS10–FS15 | Allowlist PDF/JPEG/PNG/WebP; sniff; size 5MB; max 10 | Verified |
| FS16–FS20 | Safe filenames; path traversal blocked; no overwrite via keys | Verified |
| FS21–FS25 | Association + draft-only lifecycle; soft-remove | Verified |
| FS26–FS29 | Missing file 404; safe errors; confidential headers | Verified |
| FS30–FS36 | Immutable receipt snapshots; print/PDF roles; VOID; gates | Verified |
| FS37–FS39 | Sensitive minimization on unauthorized paths | Verified |
| FS40–FS42 | Production storage readiness documented PENDING; no malware scanner claimed | Documented |
| FS43–FS48 | B1–B4 preserved; no permission expansion; findings traceable | Verified |

## Application remediations

- `apps/finance/confidential_delivery.py` — `private, no-store`, nosniff, safe disposition.
- Attachment download + receipt HTML/print/PDF wired through confidential helpers.
- Upload validation: content sniff + extension agreement; client MIME untrusted.
- Private storage `.url` raises; no public media route in `config/urls.py`.

## Residual

- **F-FILE-01 durable production storage:** PENDING ops (ephemeral disk unsuitable).
- **F-LOG-01 / F-HDR-02:** deferred to P021-B6.
- **F-PG-01:** remains OPEN.
