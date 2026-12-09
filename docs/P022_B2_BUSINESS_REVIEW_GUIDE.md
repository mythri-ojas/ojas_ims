# P022-B2 Business Review Guide

**Status:** PENDING HUMAN REVIEW — no fabricated sign-off.  
**Passwords:** use local `.uat/credentials.local.txt` only; never commit.

## Safe review procedure

1. `DJANGO_SETTINGS_MODULE=config.settings.uat` with disposable `.uat/` DB only.
2. Confirm receipt issuance remains disabled in UAT settings (synthetic override is test-only).
3. Walk: admission detail → collect payment → fee change → fee dues tabs → schedule configure → follow-ups → receipt detail/print (synthetic sample PDF in evidence pack).
4. Attempt Finance reverse (expect deny) and Director reverse on unpaid synthetic payment.
5. Record human decisions; leave unsigned if not accepted.
6. Log defects per `P022_UAT_DEFECT_MANAGEMENT_PROCESS.md`.

## Checklist

| # | Action | Pass look-for |
| ---: | --- | --- |
| 1 | Collect partial payment | Outstanding decreases by exact Decimal |
| 2 | Overpay attempt | Rejected; no mutation |
| 3 | Fee change below paid | Rejected |
| 4 | Director reverse | POSTED→REVERSED; receipt VOID if issued |
| 5 | Dues categories | Mutually exclusive; sum = outstanding |
| 6 | Follow-up settle | Auto-closes when outstanding 0 |

**Unsigned acceptance template:** `docs/P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md`.
