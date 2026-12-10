# P021 Private Storage Verification Plan (F-FILE-01)

**Status:** PENDING durable production storage.

## Requirements
- Private bucket/container; no public ACL
- App download path only; `.url` remains rejected
- Object authZ + Centre membership checks unchanged
- Confidential headers preserved
- Backup/restore of objects + DB associations

## Acceptance evidence
- Prod-like download success/denial matrix
- No public object URL
- Restore drill preserves associations

## Non-scope for BA
No provisioning performed.
