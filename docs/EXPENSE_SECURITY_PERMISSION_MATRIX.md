# Expense Security & Permission Matrix (P018-A)

**Status:** Architecture plus B1 category permissions implemented (`can_view_expense_categories` / `can_manage_expense_categories`). Expense transaction permissions remain future work.
**Approved anchors:** EX03, EX04, EX06, EX08, EX16, EX18, EX21 / C49; category roles C50.
**Repository role fact:** Accountant ⇒ existing `User.Role.FINANCE` (C26).

---

## 1. Principles

1. Server-side enforcement on every view/service — sidebar hiding is not authorization.
2. Record-scope (centre) checked before list, search, filter, aggregate, detail, download, approve, pay, reverse, edit, report.
3. Direct URL access uses the same checks as UI actions.
4. Self-approval prohibited at service layer (EX06).
5. Do not expand unrelated role permissions during architecture assessment.
6. Superuser treated as Admin for role resolution (existing pattern) — still subject to audit expectations for financial mutations.

---

## 2. Role matrix

Legend: **Y** = approved by EX*; **R** = recommended (open); **N** = deny; **—** = not applicable / out of scope.

| Capability | Director | Admin | Manager | Accountant (FINANCE) | Counsellor | Coordinator | Receptionist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| View expenses (scoped) | R | R | R | R | N | N | N |
| Create expense | **Y** EX03 | **Y** | **Y** | **Y** | N | N | N |
| Edit draft (own/scoped) | R | R | R | R | N | N | N |
| Submit / withdraw | R | R | R | R | N | N | N |
| Approve expense | **Y** EX04 | **Y** | N | N | N | N | N |
| Reject expense | R | R | N | N | N | N | N |
| Self-approve | **N** EX06 | **N** | — | — | — | — | — |
| Cancel expense | R | R | N | N | N | N | N |
| Amend approved | R | R | N | N | N | N | N |
| Record expense payment | **Y** EX08 | **Y** | N | **Y** | N | N | N |
| Reverse expense payment | **Y** EX16 | N | N | N | N | N | N |
| Manage categories | R | R | N | N | N | N | N |
| Manage recurring defs | R | R | R | R | N | N | N |
| Upload documents | R | R | R | R | N | N | N |
| Download documents | R | R | R | R | N | N | N |
| Centre-scoped reports | R | R | R | R | N | N | N |
| Organization-wide reports | R | R | N | N | N | N | N |
| Record reimbursement settlement | R | R | N | R | N | N | N |
| View student fee payments | existing | existing | existing view roles | existing | existing | existing | existing |

Category manage/view roles resolved by **C50 (D-P018-02)**. Still open for later phases: D-P018-30 (expense view), D-P018-31 (org reports), D-P018-07…13 (draft/submit/withdraw/cancel/amend).

---

## 3. Approved operation rules

| Operation | Rule |
| --- | --- |
| Create | Director, Admin, Manager, Accountant + scope (EX03) |
| Approve | Director, Admin only (EX04); not creator (EX06) |
| Pay | Director, Admin, Accountant (EX08); normally after APPROVED for ordinary obligations; retrospective EX07 paths need explicit classification |
| Reverse | Director only + reason (EX16) |

Creating does **not** grant access to all organization expense records.

---

## 4. Self-approval & conflicts

**Minimum (Approved EX06):** `approver_id != expense.created_by_id`.

**Recommended additional checks (Open D-P018-14):**

| Identity | Restrict from approving? |
| --- | --- |
| Submitter | Recommended Yes if different from creator |
| Amendment actor of pending version | Recommended Yes |
| incurred_by | Recommended Yes if captured |
| Retrospective payment recorder | Discuss — at least creator remains blocked |

**Single eligible approver is creator:** deny approval; escalate operationally outside the system; **no automatic override**.

---

## 5. Centre / record scope (EX18)

### Repository gap

No Centre model; no user↔centre assignment; no admission centre ownership; no permission scope helpers. Branding label ≠ security.

### Proposed enforcement points

| Surface | Scope rule |
| --- | --- |
| Register / search / filters | Filter queryset to authorized centres before annotate/paginate |
| Aggregations / reports / dashboard | Same scoped base queryset |
| Detail / attachments | 404/403 if centre outside scope |
| Approve / pay / reverse / edit | Re-check scope under row lock |

### Interim until Centre Foundation (D-P018-05 / C50: org-wide categories now; Centre before B2)

1. Introduce minimal Centre master + user centre membership, **or**
2. Explicit single-centre R1 mode with one active centre and org-wide roles until membership exists.

Do not hardcode Anantapuramu as sole future location.

---

## 6. Attachment access

- Authenticated download views only.
- Same expense view permission + centre scope.
- No public MEDIA URLs for financial documents.
- Validate content type/size server-side.
- Storage credentials never logged.

---

## 7. Transaction & concurrency security

| Risk | Control |
| --- | --- |
| Duplicate approve | Status guard + idempotency + row lock |
| Overpay race | Expense `select_for_update` then recompute outstanding |
| Duplicate reverse | Status terminal check |
| Stale UI approve | Revalidate status + amount snapshot |
| Sequence collision | Sequence row `select_for_update` |
| Cross-centre IDOR | Scope before get_object |

Lock order (proposed): **Centre (if needed) → Expense → related payments/attachments metadata → Sequence** (allocate early or late per approved numbering policy). Never admit-first for expense ops.

File storage: DB rollback does not remove uploaded blobs — compensate or quarantine orphans.

---

## 8. Durable evidence vs logs

| Layer | Status |
| --- | --- |
| Expense / payment / approval history rows | Authoritative durable evidence (proposed) |
| `emit_*_audit` style logs | Secondary; not transactional audit table |
| `apps.audit` | Empty stub — B19 / P021 unchanged |

Do not claim log-only helpers satisfy financial audit durability.

---

## 9. CSRF / forms / GET

- CSRF on all state-changing POSTs (existing Django).
- GET never mutates approval or money.
- Hidden fields never authorize amount, centre, or approver identity.

---

## 10. Production blockers preserved

P018-A must not enable: live MOT issuance, operational fee schedule activation, Neon access, expense operational features, or secret leakage.

Receipt base defaults remain: ISSUANCE False; EXTERNAL False; VOID_READY True; SYNTHETIC False.
