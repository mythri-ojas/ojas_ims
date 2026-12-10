# Expense Security & Permission Matrix (P018-A)

**Status:** B1 category + **B2/B2A creation (C56)** + **B3/B3A approval (C58)** + **B4/B4A pay/reverse (C60)** + **B5/B5A recurring (C62)** in `common.permissions`: view/create/submit/access/edit draft; approve/reject/withdraw/reopen/cancel (centre scope; self-decision block C57/D-P018-14); **record payment / Director reverse** (centre scope); **recurring view/create/generate** (Dir/Admin/Manager/`FINANCE`); **recurring config/pause/resume/skip** (Dir/Admin). Upload/download via expense access rules. Verified matrix **287/287** (`docs/verification/p018-b5a/`); B4 baseline **200/200** (`docs/verification/p018-b4a/`).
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
| View/create/generate recurring | **Y** C61 | **Y** | **Y** | **Y** | N | N | N |
| Manage recurring config / pause / skip | **Y** C61 | **Y** | N | N | N | N | N |
| Upload documents | R | R | R | R | N | N | N |
| Download documents | R | R | R | R | N | N | N |
| Centre-scoped reports | R | R | R | R | N | N | N |
| Organization-wide reports | R | R | N | N | N | N | N |
| Record reimbursement settlement | R | R | N | R | N | N | N |
| View student fee payments | existing | existing | existing view roles | existing | existing | existing | existing |

Category manage/view roles resolved by **C50 (D-P018-02)**. B3 transitions **C57** (D-P018-10…12, 14); **D-P018-13** amendments deferred. **D-P018-31 / ER26 (C63):** org-wide reporting for Director (and Admin per accepted CF org-wide centre access); Manager/`FINANCE` centre-scoped operational reporting only; Counsellor denied.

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

**Implemented (C57 / D-P018-14):** block approve/reject when actor is `created_by`, `submitted_by`, or `incurred_by`. Withdraw allowed for creator/submitter (not self-reject).

**B4 (C59):** pay/reverse use centre scope + role helpers; retrospective EX07 paths use `is_retrospective` + proof rules; no student `Payment` reuse.

**Single eligible approver is creator:** deny approval; escalate operationally outside the system; **no automatic override**.

---

## 5. Centre / record scope (EX18)

### Repository fact (CF + B2)

`core.Centre` + `UserCentreMembership` + selection helpers exist. **B2/B3/B4** apply centre scope on list/detail/create/edit/submit/attachments, approval, and payment actions (`can_access_expense` + approval/payment helpers).

### Enforcement points (B2/B3/B4 live)

| Surface | Scope rule |
| --- | --- |
| Register / search / filters | Filter queryset to authorized centres before annotate/paginate |
| Aggregations / reports / dashboard | Same scoped base queryset |
| Detail / attachments | 404/403 if centre outside scope |
| Approve / pay / reverse / edit | Re-check scope under row lock |

D-P018-30 resolved (C55): view expenses = create roles (Director/Admin/Manager/`FINANCE`), scoped. D-P018-31 resolved (C63/C64): reports use the same role + centre authorization as expense view; Manager financial visibility not expanded merely because reports exist. **P018-B7 / C65:** dashboard expense sections use the same `can_view_expenses` gate; Counsellor and other unauthorized roles omit the section entirely.

---

## 6. Attachment access — **B2 implemented**

- Authenticated private download views; no public MEDIA URLs; P021-B5 adds `private, no-store` / nosniff on attachment downloads (`confidential_delivery`).
- Same `can_access_expense` + centre scope as parent expense.
- Server-side type/size limits (D-P018-19). **No malware scanning in R1** — residual risk; production needs durable private storage (D-P018-20).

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
| Expense / approval / payment history rows | Authoritative durable evidence (approval + payment **implemented** B3A/B4A) |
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
