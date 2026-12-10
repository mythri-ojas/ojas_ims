# P016-B4 / B4A verification evidence (synthetic only)

Generated from isolated SQLite + synthetic actors/students. No production data.

## Automatic VOID PDF

| File | Purpose |
| --- | --- |
| `MOT20270-VOID.pdf` | VOID PDF after `reverse_payment` on synthetic MOT20270 |
| `MOT20270-ISSUED-before-reverse.pdf` | Same receipt before reverse (contrast) |
| `B4A-MOT20270-VOID.pdf` | End-to-end lifecycle VOID PDF |
| `MOT20270-VOID-page1.png` | Rendered A5 page (2×) |
| `MOT20270-VOID-page1-gray.png` | Grayscale readability check |
| `void_evidence_meta.txt` | Status / snapshot / filename assertions |

## Browser responsive screenshots (P016-B4A)

| File | Viewport / surface |
| --- | --- |
| `reverse-320.png` … `reverse-1920.png` | Payment reverse UI |
| `admission-history-320.png`, `admission-history-768.png` | Payment history Issued/VOID |
| `receipt-void-320.png`, `receipt-void-1440.png` | VOID receipt detail |

**Observed:** Reverse page shows MOT VOID warning and refund distinction; VOID detail shows Ananthapur branding, Student Copy, no GSTIN; payment-history table scrolls inside the card on narrow viewports after CSS containment fix.

**Operational note:** Previously downloaded ISSUED PDFs cannot be remotely recalled; OjasIMS status is authoritative.
