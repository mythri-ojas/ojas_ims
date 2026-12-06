# ORM notes (P018-B6)

Register and reports use:

- Centre scope before filter/aggregate/paginate
- Correlated subquery for `paid_amount` (no payment join multiplication)
- `Exists` for payment_mode and recurring origin filters
- Grouped `values().annotate()` for category/vendor/mode
- Separate payment querysets for period payment metrics

Synthetic population checks exercised via acceptance ORM scenarios and focused register loads. Uncontrolled N+1 avoided for list annotations. Recurring report reuses B5 summary helpers.

PostgreSQL concurrency / EXPLAIN plans: pending isolated local PostgreSQL (not Neon).
