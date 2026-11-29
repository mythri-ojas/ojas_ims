# OjasIMS — Standalone Frontend Prototype

HTML/CSS/Bootstrap/vanilla JS application for demonstration and review.

## Run

1. Extract the project ZIP.
2. Open the `OjasIMS` folder in VS Code.
3. Use **Live Server** on `index.html` (or `python -m http.server 8000` from this directory).
4. Open the local HTTP URL. Do not use `file://` because pages are fetched dynamically.

## Screens

- Dashboard: period dropdown, six KPI cards, latest admissions, course-wise enquiries.
- Enquiry: existing enquiry cards, filters, new enquiry, follow-ups, conversion to admission.
- Admission Management: five KPI cards, course/batch/search/date filters, Pay Due, View, New Admission and Start New Batch.
- Start New Batch: generated number (faculty initial + two course letters + DDMMYY + HHMM AM/PM), dates, timing, salary, standard fee.
- New Admission: existing batch selection, auto-populated course/faculty/duration/standard fee, agreed fee, Cash/Online/Multi Payment, receipt.
- Revenue Dashboard: date filters, five KPIs, batch statuses, batch-level finance and admissions, expenses and salary allocations.

## Important accounting interpretation

- The Revenue Dashboard filters **batches by start date**, **admissions by admission date**, **payments by payment date**, and **expenses by expense date**.
- Batch total revenue = sum of agreed fees for admissions assigned to that batch (all dates).
- Batch receipts = successful payments in selected date range; batch dues = current outstanding fees for that batch.
- Gain = receipts in selected period minus recorded faculty salary payments in selected period. This is NOT net profit; other operating expenses and taxes are excluded.
- Faculty salaries can be allocated across multiple batches; partial payments are supported.
- Receipt template does NOT invent a GSTIN or tax rates. Configure actual legal company particulars and applicable GST rules before using as a tax invoice.

## Security and deployment

This is a **prototype only**. Data is stored in localStorage per browser and is not shared between devices. There is no login, server-side validation, audit trail, concurrent-safe numbering, or database transaction. Never enter real student, financial, or confidential data. For production implement Django APIs, PostgreSQL, role-based permissions, server-generated receipt/admission numbers, tax configuration, and audit logging.

## Existing data

Sample records and legacy batches are provided for demonstration. Existing browser localStorage under `ojasims_dynamic_v1` is read where compatible. To reset demo data, clear site localStorage in browser devtools.
