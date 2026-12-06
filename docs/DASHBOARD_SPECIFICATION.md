# Operations Dashboard Specification

**Task:** OjasIMS-R1-P007  
**Surface:** `/` (`dashboard`)  
**Layout:** authenticated shell (`templates/layouts/base.html`)

## Functional requirements

Provide a centralized operations overview for institute staff covering admissions, enquiries, batches, follow-ups, and collections—using only data the Django models can support today.

## KPI definitions

| Order | KPI | Status | Calculation | Navigation |
| --- | --- | --- | --- | --- |
| 1 | Total Admissions | Live | Count of `Admission` with `status=ACTIVE` | Admissions list `?status=active` |
| 2 | Total Enquiries | Live | `Enquiry.objects.count()` | Enquiry list |
| 3 | Ongoing Batches | Live | `Batch.objects.filter(status=ONGOING).count()` | `/batches/?status=ongoing` |
| 4 | New Enquiries | Live | `status = NEW` | Enquiry list `?status=NEW` |
| 5 | Enquiry Follow-ups | Live | Enquiries with `next_follow_up_at <= now`, excluding Converted, Closed, Not Interested. Counts enquiries, not follow-up history rows. | `/enquiries/follow-ups/?category=due` (same due-now definition as P010) |
| 6 | Dues Follow-ups | Live (P017-B4 / **DB03** / C47) | Distinct authorized OPEN fee follow-ups with `next_follow_up_date` on or before Asia/Kolkata business date (Overdue + Due Today). Excludes CLOSED and Upcoming. Counts follow-ups once even if also missed-promise. | Fee Dues `?tab=followups&fu_class=action_due` |

Unauthorized fee-follow-up viewers still see an unavailable Dues Follow-ups card (not a fabricated financial zero). Authorized empty populations show `0`.

## Sections

| Section | Status | Data source |
| --- | --- | --- |
| Latest Admissions | Live (P014) | Active admissions: student, course, batch, date (payments still unavailable) |
| Course-wise Enquiries | Partial / live | Latest 10 enquiries by `-created_at`, `-id`. One course per enquiry. Preferred timings not stored (B2) → “Not captured”. |
| Enquiry Follow-ups Due | Live | Same queryset as KPI 5, limited to 10 rows. Section “View due follow-ups” opens the P010 due filter. Row Follow-up actions open the enquiry detail modal (`?record_followup=1`), not the POST-only create URL. |
| Unified Financial Overview | Live (P020-B5 / C92–C93) | Cross-domain period activity, current balances, trends, Centre comparison (gated), Financial Action Centre. Presentation via `unified_financial_dashboard.py`; reuses B1–B4 `evaluate_metric` / Centre helpers. GET `uf_period|uf_start|uf_end|uf_centre`. FI17 student Centre unavailable. See `UNIFIED_FINANCE_DASHBOARD_SPECIFICATION.md`. |
| Fee Dues & Follow-up Overview | Live (P017-B4 / C47) | Six financial summary cards + outstanding distribution + Follow-up Action Centre (eight metrics). Reuses Fee Dues helpers. Asia/Kolkata as-of date. Permission-gated (fee dues vs follow-up view roles). |
| Expense Overview | Live (P018-B7 / C65–C66) | Six expense financial cards + Expense Action Centre + six-month trend + category analysis + today’s expense payments + recent expenses. Reuses B6 `expense_reports` via `expense_dashboard.py`. Centre-scoped. Hidden when unauthorized (not ₹0). |
| Faculty Compensation Overview | Live (P019-B6 / C79–C80) | Six faculty compensation cards + Action Centre + settlement distribution + six-month trend + reversal layers + Top 5 outstanding. Reuses B5 `faculty_compensation_reports` via `faculty_compensation_dashboard.py`. Hidden when unauthorized (not ₹0). Historical as-of deferred. |
| Action Centre | Unavailable | Needs admissions grouped by batch (distinct from Fee Follow-up Action Centre / Financial Action Centre) |
| Today’s Collections | Live (P015) | Valid POSTED collections + gross/adjustments/net for payment-view roles |

## Query logic

Implemented in `apps/core/dashboard.py` → `build_dashboard_context()`.

1. One aggregate for total and new enquiry counts.  
2. One count for due follow-ups.  
3. One sliced follow-up list with `select_related("course", "assigned_to")`.  
4. One sliced recent-enquiry list with `select_related`.
5. One count for ongoing batches (`status=ONGOING`).

Approximate budget: 5 queries. No Redis or Celery.

## Permissions

Dashboard remains `@login_required` only, matching the pre-P007 behaviour. Enquiry data on the dashboard is visible to any authenticated role, including Finance. A broader role matrix is deferred (B15 / proposed P5).

## Missing dependencies

- Admission payments / dues (B6, B8); admission records exist (C25)
- Batch Management (implemented P013; capacity enforcement still B17)
- Finance Management (payments, modes, dues B6, B8, B10) — P015-A proposal only in `docs/FINANCE_PAYMENT_SPECIFICATION.md`
- Enquiry preferred timings / multi-course (B2)

### Finance collections (P015-B2 / C27 — implemented)

Today’s Collections (payment-view roles):

- **Valid recorded collections (POSTED)** — total / cash / online from POSTED rows where `payment_date` = local today (C27 meaning unchanged). Batch-wise by `batch_at_payment` (C28); null snapshot = Unallocated Historical Collections.
- **Gross / adjustments / net (C30)** — gross recorded by `payment_date` (includes later-reversed); reversal adjustments by actual `reversed_at` local day (mode + payment-time batch / unallocated); net = gross − adjustments (may be negative). Adjustments are accounting corrections, not refunds or expenses.

Latest Admissions payment status uses valid POSTED net paid. Dedicated **Fee Dues** sidebar workspace is live (**P017-B1** / C34) through unified tabs (**P017-B3.5** / C45). **P017-B4 / C47 / DB01–DB12:** Operations Dashboard Fee Dues overview reuses authoritative helpers (`pending_fee_base_queryset`, `aggregate_pending_summary`, `aggregate_portfolio_due_summary`, follow-up classification/count helpers). Distribution categories: Confirmed Overdue, Due Today, Upcoming, Unscheduled, Review Required — pending-population review amount reconciles to total outstanding. Do not invent a second financial engine. Do not count agreed fees, fee approvals, reverse adjustments, or MOT receipt rows as new collections (P016 receipts are documentation of Payment, not a second cash event). **P016-B4:** Receipt VOID does not create a second financial adjustment; only the payment reversal adjustment is counted. Profit labels blocked by B10. **P018-A / C49:** future expense KPIs (actual org-funded payments, pending approval, approved unpaid, recurring upcoming) must reuse authoritative scoped helpers — do not invent a second money engine; do not treat collections−expenses as profit (P020 contract in expense specs). Not implemented.

## Acceptance criteria

- Six KPI cards in the required order with live or unavailable states.
- No fake statistics or invented payment/batch values.
- Latest Admissions shows live rows; payment status for authorized viewers (C27).
- Today’s Collections shows live totals or empty/unauthorized states; action centre still unavailable.
- Course-wise enquiry table uses real enquiry rows and existing actions.
- Responsive layout without page-level horizontal scroll.
- Automated tests cover counts, ordering, empty/unavailable states, and access.
