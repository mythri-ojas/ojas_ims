# P021-B4 — Transaction Lock Order Matrix

| Workflow | Lock order |
| --- | --- |
| Student payment / receipt | Admission → Payment → ReceiptSequence → Receipt |
| Student reverse / VOID | Admission → Payment → Receipt |
| Expense payment / reverse | Centre → Expense → ExpensePayment (+ sequence) |
| Faculty payout / reverse | Entitlement → Payout (+ sequence) |
| Fee change approve | Admission → FeeChangeRequest |
| Recurring generate | Recurring template/occurrence → Expense |

SQLite `select_for_update` does not prove PostgreSQL row locking (F-PG-01).
