# P021 Financial Integrity Review (P021-A)

Baseline: P020-BA / C96. No remediation in this phase.

## 1. Authoritative services (actual)

| Domain | Entry services (representative) |
| --- | --- |
| Student payments | `record_payment`, `reverse_payment` in `apps/finance/services.py` |
| Receipts | Issuance/VOID helpers gated by `RECEIPT_*` settings |
| Fee change | Fee change request approve/reject services |
| Fee schedules / follow-ups | Schedule + follow-up lifecycle services |
| Expenses | `create_expense_draft`, submit/approve/reject, `record_expense_payment`, `reverse_expense_payment` |
| Recurring | Recurring generate/skip/pause services |
| Faculty compensation | agreement/entitlement/payout + reverse services |

Common patterns: `@transaction.atomic`, `select_for_update(of=("self",))` or centre/expense locks, Decimal quantization, reason-required reversals, Director-centric reverse authority.

## 2. Approvals

| Workflow | Self-approval | Decide roles |
| --- | --- | --- |
| Fee change | Counsellor requests; Admin/Director approve | No Manager/Finance approve |
| Expense approve | No self-approval (matrix) | Director/Admin |
| Faculty entitlement approve | No self-approval | Admin/Director patterns |
| Fee follow-up closure | Owner requests; DIR/ADM/MGR decide | |

Stale/duplicate/concurrent approval races: mitigated in services where locks exist; **PostgreSQL verification pending**.

## 3. Numbering

Observed sequence families include ADM, PAY, MOT (receipts), FUP, EXP, EXPPAY, REC, FCPAY / entitlement/agreement sequences (exact codes per models). Allocation occurs inside atomic service paths with sequence row locks — **not** on GET report/dashboard.

## 4. Immutability / bypass

| Path | Risk |
| --- | --- |
| Service API | Intended control plane |
| Model `save()` guards | Partial |
| `QuerySet.update` / bulk / raw SQL | Bypass risk (**F-FIN-01**) |
| Django admin | Bypass risk (**F-ADM-01**) |
| Management commands | Operator trust |

DB triggers / CHECK expansions: proposed for B4 design only — **not** implemented in A.

## 5. Receipts

- Payment↔receipt relationship with snapshots.  
- Print/PDF separately authorized from view.  
- PDF cache private/no-store.  
- Live issuance requires ENABLED + EXTERNAL_REGISTER_VERIFIED + VOID ready.  
- **Do not activate** in this phase.

## 6. Reporting integrity

P020 envelopes: unavailable/restricted/zero distinct; EX20; FI17; GET read-only; Centre scope before aggregation.

## 7. PostgreSQL

SQLite tests do not prove production concurrency. Required before production: concurrent collect/reverse/approve/membership tests + EXPLAIN on hot aggregations.
