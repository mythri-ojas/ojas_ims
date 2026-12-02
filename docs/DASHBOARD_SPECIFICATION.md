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

Today’s Collections (payment-view roles): total / cash / online from POSTED `finance.Payment` where `payment_date` = local today. Cash = Cash mode; online = UPI + Bank Transfer + Card; total = cash + online. Batch-wise table groups by **`Payment.batch_at_payment`** (C28). Payments with null snapshot appear as **Unallocated Historical Collections**. Attributed batch rows + unallocated = overall total. Latest Admissions shows derived payment status for the same viewers (updates after approved fee changes via revised `agreed_fee`, without counting approvals as collections — C29). Dues Follow-ups KPI remains unavailable. Do not count agreed fees or fee-change approvals as collections. Profit labels remain blocked by B10. REVERSED excluded. No new global fee-approval KPI.

## Acceptance criteria

- Six KPI cards in the required order with live or unavailable states.
- No fake statistics or invented payment/batch values.
- Latest Admissions shows live rows; payment status for authorized viewers (C27).
- Today’s Collections shows live totals or empty/unauthorized states; action centre still unavailable.
- Course-wise enquiry table uses real enquiry rows and existing actions.
- Responsive layout without page-level horizontal scroll.
- Automated tests cover counts, ordering, empty/unavailable states, and access.
