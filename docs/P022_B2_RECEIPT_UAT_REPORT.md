# P022-B2 Receipt UAT Report

**Operational MOT issuance:** DISABLED  
**Synthetic path:** ENABLED only under test `override_settings(RECEIPT_ISSUANCE_ENABLED=True, RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True, RECEIPT_EXTERNAL_REGISTER_VERIFIED=False)`  
**Sample PDF:** `docs/verification/p022-b2/synthetic-receipt-sample.pdf` (MOT20270)  
**Human review:** PENDING HUMAN REVIEW  

Verified: disabled-by-default, synthetic issue, immutable snapshots (std/agreed/prev/current/total/outstanding), PDF `%PDF`, reprint same MOT, auto-VOID on reverse preserving number/snapshot, no retrospective receipt when gates off.

Visual raster inspection (A5 419.53 × 595.28) covered the retained sample, issued snapshot receipt, VOID watermark, long names/course/reference wrapping, and large INR amounts. Evidence: `docs/verification/p022-b2/pdf-pages/` and `docs/verification/p022-b2/33-b2a-gap-completion.md`.
