# P022-B2A gap completion — missing mandatory evidence

**Status:** PASS  
**Phase:** P022-B2 / B2A  
**Date:** 10 December 2026  
**Engine:** SQLite (`config.settings.test`, in-memory)  
**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED

Previously successful B2 scenario, browser, and regression evidence was retained. The gates below were completed because repository evidence was missing or limited to PDF signature checks.

## Receipt PDF visual verification

A5 points: **419.53 × 595.28**. Each generated sample is one page.

| Sample | Evidence | Visual result |
| --- | --- | --- |
| Retained browser sample MOT20270 | `pdf-pages/synthetic_receipt_sample_p1.png` | Logo, Student Copy, navy/teal layout, ₹500.00, amount in words, no clipping |
| Issued snapshot MOT20271 | `pdf-pages/b2_issued_snapshot_p1.png` | Standard ₹18,000.00; agreed ₹15,000.00; previous ₹5,000.00; current ₹4,000.00; total ₹9,000.00; outstanding ₹6,000.00 |
| VOID MOT20271 | `pdf-pages/b2_void_snapshot_p1.png` | VOID banner and watermark; same MOT; snapshot still ₹9,000.00 / ₹6,000.00; live balance after reverse ₹5,000.00 / ₹10,000.00 |
| Long name, course, UPI reference | `pdf-pages/b2_long_content_p1.png` | Wrapped within page; no overlap of fee rows |
| Large amount | `pdf-pages/b2_large_amount_p1.png` | ₹1,23,456.78; Indian grouping ₹2,50,000.00; amount in words includes paise |
| HTML print | `screenshots/14_receipt_print_1440.png` | Same MOT20270, Student Copy, ₹500.00, amount in words |

No GSTIN, CIN, or PAN appeared on the inspected receipts. Rupee symbol rendered. Computer-generated wording present.

## Idempotency and rollback

Idempotent retry of key `b2a-idem` returned the same payment. POSTED count **1**. Paid **3000.00**.

| Case | Result |
| --- | --- |
| Payment number allocation failure | ValidationError; payments remain 0; paid 0.00 |
| Reversal save failure | RuntimeError; payment remains POSTED; paid remains 1000.00 |
| Fee-change approval failure | RuntimeError; request remains PENDING; agreed fee remains 15000.00 |
| Receipt save failure | ValidationError; receipt count unchanged; MOT sequence unchanged; payment for the key not committed |
| VOID failure during reversal | ValidationError; payment remains POSTED; receipt remains ISSUED; paid remains 900.00 |
| Allocation failure | ValidationError; payment count unchanged; MOT sequence unchanged; paid remains 3000.00 |

Focused pytest of the corresponding rollback tests: **8 passed**.

## Manual closure

Manual approval closed the follow-up. Outstanding remained **10000.00**. Paid remained **2000.00**. Outstanding at closure **10000.00**.

## Promise fulfillment

Baseline eligible paid **0.00** (₹3,000 before the promise is excluded). After ₹1,500: eligible **1500.00**, remaining **2500.00**, status Partially Fulfilled. After ₹2,500: eligible **4000.00**, fulfilled on time. After reversing ₹2,500: eligible **1500.00**, remaining **2500.00**, not fulfilled.

Replacement and cancellation: `test_replacement_and_cancellation` passed.

## Outstanding distribution and dashboard

| Category | Amount |
| --- | ---: |
| Confirmed overdue | 7000.00 |
| Due today | 3000.00 |
| Upcoming scheduled | 10000.00 |
| Unscheduled outstanding | 5000.00 |
| Review required | 2000.00 |
| Category sum | 27000.00 |
| Outstanding sum | 27000.00 |
| Variance | **0.00** |

Dashboard cards matched the same population: total outstanding **27000.00**, reconciles **true**, card variance **0.00**.

## Daily collections

Posted by mode on the isolated run: CASH **1000.00**, UPI **2000.00**, BANK_TRANSFER **3000.00**, CARD **400.00**. Cash **1000.00**. Online **5400.00**. Posted total **6400.00**.

## Cross-period reversal

Payment **4000.00** dated **2026-11-15**, reversed at **2026-12-15 12:00 IST**.

| Period | Gross | Valid | Reversal adjustment | Net |
| --- | ---: | ---: | ---: | ---: |
| November 2026 | 4000.00 | 0.00 | 0.00 | 4000.00 |
| 15 December 2026 | 0.00 | 0.00 | 4000.00 | -4000.00 |

Variance against the required event amounts: **0.00**.

## Schedule revision and reopened review

Draft revision preserves previous version; revision without reason rejected; stale revision rejected. Reversal after settlement creates a reopen review. Settlement resolves a pending reopen review. New follow-up resolution is idempotent. Resolution without follow-up passed.

## Receipt reprint, authorization, legacy payments

Repeated PDF download, unauthorized download rejection, VOID presentation, long content rendering, and historical payment without retrospective receipt: **passed** in the focused presentation tests.

## Cleanup

Verification used `config.settings.test` in-memory SQLite. `.uat/` is absent after execution. Synthetic PDF evidence retained. Unrelated P021-BA PNG modifications were not staged.
