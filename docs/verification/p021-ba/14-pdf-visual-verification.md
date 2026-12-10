# PDF visual verification

Raster evidence: `pdf-pages/void_receipt_p1.png`, `pdf-pages/long_receipt_p1.png` (pypdfium2).

Inspected: Mythri Ojas logo; A5 layout; VOID watermark/banner + actor/reason; Student Copy; computer-generated statement; INR amounts + amount in words; Unicode Devanagari student name; XSS-like `<Q>` escaped as text; long UPI reference wraps.

Residual: FreeSans lacks full CJK coverage — course name `漢字` may render as missing-glyph boxes. Not a development security blocker; font expansion deferred.
