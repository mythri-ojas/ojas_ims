# 07 — Browser and Accessibility

## Browser harness

`docs/verification/p020-ba/_browser_verify.py`

- 28 meaningful configurations × 7 widths (320, 375, 390, 768, 1024, 1440, 1920) = **196**
- Isolated SQLite; local runserver `127.0.0.1:8817`
- Screenshots under `screenshots/`
- Results: `browser-summary.json`, `browser-results.json`, `browser-run.txt`

## Configurations covered

Director/Admin/Manager/FINANCE/Counsellor/no-finance dashboards; org-wide; single Centre; Centre comparison; empty_fin; restricted domain; FI17 student Centre; historical/custom periods; trends; Action Centre; overview; student/expense/faculty/outflows/receivables/payables/reversals/payment_mode; search/pagination; drill/mobile.

## B6 defect retests

| Defect | Retest |
| --- | --- |
| empty_fin mobile overflow | Config `10_empty_fin` — Escape on mobile + overflow check |
| Counsellor 403 console noise | Configs `05_counsellor_dash` / `11_restricted_domain` use dashboard (not forbidden report URL); authorization unchanged |

## Accessibility (development checks — not certification)

- Keyboard Escape closes mobile offcanvas during mobile captures
- Form labels for report/period/centre filters present in HTML
- Table header semantics in report templates (from B6)
- Chart text alternatives / non-color status from accepted design system
- Focus-visible styles from existing shell
- **Not claimed:** full WCAG 2.2 AA certification

## Branding

Official asset preserved: `static/images/branding/mythri-ojas-logo.jpg` (and derived UI sizes). Navy/teal + Inter / Plus Jakarta Sans + INR tabular formatting preserved.
