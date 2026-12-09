# P022-B2 Receipt UAT Report

**Operational MOT issuance:** DISABLED  
**Synthetic path:** ENABLED only under test `override_settings(RECEIPT_ISSUANCE_ENABLED=True, RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True, RECEIPT_EXTERNAL_REGISTER_VERIFIED=False)`  
**Sample PDF:** `docs/verification/p022-b2/synthetic-receipt-sample.pdf` (MOT20270)  
**Human review:** PENDING HUMAN REVIEW  

Verified: disabled-by-default, synthetic issue, immutable snapshots (std/agreed/prev/current/total/outstanding), PDF `%PDF`, reprint same MOT, auto-VOID on reverse preserving number/snapshot, no retrospective receipt when gates off.
