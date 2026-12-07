# P021-B5 — Production Storage Readiness

**Status: DURABLE PRIVATE PRODUCTION STORAGE VERIFICATION PENDING**

## Required capabilities (provider-neutral)

- Durability across app restarts / multi-instance
- Private-by-default object ACLs
- Encryption in transit; at-rest where supported
- Least-privilege credentials; no public buckets for financial evidence
- Backup / recovery / retention / secure deletion
- Access revocation aligned with membership revoke
- Configuration validation and failure monitoring

## Current application posture

- Local `FileSystemStorage` under `MEDIA_ROOT/private` suitable for isolated dev/test only.
- Render ephemeral filesystem is **not** durable production storage.
- No production buckets provisioned; `.env` unchanged; no paid infrastructure created.

## Blocker

Production go-live for private financial files remains blocked until durable private storage is provisioned and verified outside this development phase.
