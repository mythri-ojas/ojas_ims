# P017-B2A operational activation readiness assessment

## A. Functional acceptance — PASS

- Schedule database foundation (`0006`)
- Draft configuration (Director/Admin/Counsellor)
- Baseline payment identity (`0007`)
- FIFO allocation inside `record_payment`
- Reconciliation Option A + review events (`0008`)
- Enhanced stale-draft protection (`0009`)
- Historical schedule isolation
- Dynamic installment balances / due / overdue / aging
- Fee Dues workspace integration
- Empty replacement (BD-Z1) prepare + synthetic activate
- Consolidated E2E A–F PASS

## B. Local technical acceptance — PASS

- Migration safety fresh + sequential `0006–0009`
- Full automated regression **528 passed**
- Financial atomicity / rollback covered by existing suites + B2A scenarios
- Permission enforcement preserved (review resolution Director/Admin only)
- Audit hooks remain fail-closed on raise (transactional)
- ORM Fee Dues query budget 66 (5 admissions)
- Responsive evidence reused from unchanged pages (B2.2 / B2.4 / B2.5)
- Fail-closed activation guard verified (service, synthetic-without-flag, POST view)

## C. Operational release dependencies — OPEN

1. PostgreSQL concurrency execution (see `postgresql-concurrency-plan.md`) — **NOT EXECUTED**
2. B19/P021 financial integrity hardening (raw SQL / `QuerySet.update` / admin bypass risks remain)
3. Approved operational activation procedure + explicit release authorization
4. Financial UAT with real institute workflows
5. Production configuration verification (receipt flags remain False/gated)
6. Backup and recovery readiness

## D. Receipt release dependencies — OPEN

1. External MOT register verification
2. Physical receipt book reconciliation
3. Approved receipt cutover
4. Live receipt issuance authorization (`RECEIPT_ISSUANCE_ENABLED` + external verified)
5. Statutory registered-office and CIN verification

## Lock-order assessment (actual)

| Operation | Observed order |
| --- | --- |
| Payment collection | Admission → Payment → (ReceiptSequence → Receipt when issuing) → FIFO installment/allocation locks |
| Payment reversal | Admission → Payment → Receipt (VOID) → allocation reverse → review flag |
| Fee-change approval | Admission → FeeChangeRequest → review flag on schedule |
| Draft configure / revise | Admission → FeeSchedule draft rows |
| Review replacement prepare | Admission → current schedule → draft uniqueness check |
| Synthetic activation | Admission → draft → prior ACTIVE → installments → baseline capture |

Deadlock risk: concurrent payment vs activation on same admission relies on admission-first locking; **not proven under PostgreSQL**.

## B19 / P021 limitations

Ordinary app paths enforce invariants via services + model `full_clean` / DB constraints. Remaining bypass risks:

- Raw SQL / `QuerySet.update` on financial tables
- Django admin (read-only for allocation/baseline/review; other models may still allow unsafe edits depending on admin config)
- Management commands / shell
- Direct model saves that skip service orchestration

No ordinary view path was found that enables operational ACTIVE while `schedule_activation_is_ready()` is False.

## Decision summary

| Item | Status |
| --- | --- |
| Installment functional acceptance | PASS |
| Local technical acceptance | PASS |
| PostgreSQL concurrency | NOT EXECUTED |
| Operational activation authorization | NOT GRANTED |
| Operational activation gate | BLOCKED |
| Live MOT issuance | BLOCKED |

Installment management development is accepted in the isolated verified environment. It is **not** production-ready for operational schedule activation solely because SQLite acceptance passed.
