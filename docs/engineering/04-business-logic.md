# Business Logic

Authoritative rules run in Django. The browser must not calculate stored fees, dues, salaries, or receipt numbers.

## Money and history

- Use `Decimal` and integer minor units only when a model already does. Format INR in the presentation layer with Indian grouping.
- Label standard fee, agreed fee, discount, collections, outstanding dues, expenses, and faculty share separately.
- Do not call collections minus faculty payments “profit” unless the approved rules include the relevant expenses.
- Do not delete or silently edit posted financial rows. Corrections, refunds, reversals, and fee changes need an approved workflow and an audit record.

## Do not invent these rules

Leave numbering and policy unimplemented until `docs/DECISION_LOG.md` shows an approval:

- Admission numbers, receipt numbers, and batch numbers
- Course fee amounts and faculty share percentages
- Who may change an agreed fee after a payment
- Who may cancel an admission
- GST, tax invoice fields, and legal entity lines on receipts

The prototype’s batch-number formula and any hardcoded course fees are demonstrations, not approved Django behavior.

## Transactions

Generate identifiers in a concurrency-safe way (`select_for_update`, a retry on unique conflict, or a database sequence). The current enquiry code uses `Max()` and is not safe under concurrent creates; do not copy that pattern into new numbers.

```python
amount = Decimal(value).quantize(Decimal("0.01"))
```

Keep enquiry follow-up history. Setting status to Converted is not an admission until an admission record is created by an approved conversion flow.
