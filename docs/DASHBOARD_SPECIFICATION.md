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
| 6 | Dues Follow-ups | Unavailable | No payment / due model | None |

Unavailable KPIs render an em dash and a short dependency reason. They never show a fabricated `0`.

## Sections

| Section | Status | Data source |
| --- | --- | --- |
| Latest Admissions | Live (P014) | Active admissions: student, course, batch, date (payments still unavailable) |
| Course-wise Enquiries | Partial / live | Latest 10 enquiries by `-created_at`, `-id`. One course per enquiry. Preferred timings not stored (B2) → “Not captured”. |
| Enquiry Follow-ups Due | Live | Same queryset as KPI 5, limited to 10 rows. Section “View due follow-ups” opens the P010 due filter. Row Follow-up actions open the enquiry detail modal (`?record_followup=1`), not the POST-only create URL. |
| Action Centre | Unavailable | Needs admissions grouped by batch |
| Today’s Collections | Unavailable | Needs finance payments, modes, and batch links |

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

Latest Admissions payment status uses valid POSTED net paid. Dedicated **Fee Dues** sidebar workspace is live (**P017-B1** / C34) and now includes scheduled due cards (**P017-B2.5** / C39 / **OD15**). Dashboard **Dues Follow-ups** KPI remains unavailable until **P017-B4** (**OD21** — Outstanding, Overdue, Due today, Pending Fee Admissions, Fee follow-ups). Do not populate the dashboard dues placeholder from outstanding admission counts. Do not count agreed fees, fee approvals, reverse adjustments, or MOT receipt rows as new collections (P016 receipts are documentation of Payment, not a second cash event). **P016-B4:** Receipt VOID does not create a second financial adjustment; only the payment reversal adjustment is counted. Profit labels blocked by B10.

## Acceptance criteria

- Six KPI cards in the required order with live or unavailable states.
- No fake statistics or invented payment/batch values.
- Latest Admissions shows live rows; payment status for authorized viewers (C27).
- Today’s Collections shows live totals or empty/unauthorized states; action centre still unavailable.
- Course-wise enquiry table uses real enquiry rows and existing actions.
- Responsive layout without page-level horizontal scroll.
- Automated tests cover counts, ordering, empty/unavailable states, and access.
