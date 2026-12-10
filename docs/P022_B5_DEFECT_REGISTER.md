# P022-B5 Defect Register

| ID | Severity | Area | Description | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| B5-D01 | S3 | Responsive usability | KPI currency values wrapped the final digits onto a second line on narrow cards, reducing readability of financial amounts. | VERIFIED CLOSED | CSS keeps `.ojas-kpi-value` on one line. Browser recheck at 375px and 1440px showed amounts such as ₹58,500.00 and ₹18,500.00 on one line. Overflow remained 0. |

No unresolved mandatory critical or high-severity security or financial defects remain.

Human business review remains PENDING HUMAN REVIEW.
