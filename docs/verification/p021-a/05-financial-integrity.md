# 05 — Financial Integrity Evidence

See `docs/P021_FINANCIAL_INTEGRITY_REVIEW.md`.

Highlights:

- Atomic services + `select_for_update` on payment/expense/FC paths.
- Director-centric reversals with reasons.
- Issuance gates fail-closed.
- Bypass risks: admin + QuerySet.update (**F-FIN-01**, **F-ADM-01**).
- PostgreSQL concurrency pending (**F-PG-01**).
