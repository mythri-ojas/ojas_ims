# Unified Finance — Centre Scope Compatibility Matrix (P020-A / C82)

**Policy:** Apply role + Centre authorization **before** aggregation (FI16). Unauthorized/unavailable ≠ zero (FI18). Legacy student Centre ownership must not be inferred (FI17).

Centre Foundation references: `CENTRE_FOUNDATION_SPECIFICATION.md`, `CENTRE_AUTHORIZATION_PERMISSION_MATRIX.md`.  
Org-wide roles: Director, Admin (`CENTRE_ORG_WIDE_ROLES`). Others: active membership scope. Revoked membership → no Centre access. Revalidate per request.

---

## 1. Role × domain visibility (module permission first)

| Role | Student collections / dues | Ordinary expense | Faculty compensation | Notes |
| --- | --- | --- | --- | --- |
| Director | Yes (payment/dues flags) | Yes | Yes | Org-wide Centre |
| Admin | Yes | Yes | Yes | Org-wide Centre |
| Manager | Per existing flags | Per expense + membership | Per FC + membership | Membership-scoped |
| FINANCE | Payment/dues/expense per flags | Yes + membership | Per FC flags + membership | Membership-scoped Centres |
| Counsellor | Limited (typically no finance collect; view per flags) | Usually no | Usually no | Do not invent grants |
| No active membership (non org-wide) | May see student finance **without** reliable Centre filter | No Centre-scoped expense/FC | No | Combined Centre metrics unavailable |
| Revoked membership | Lose Centre-scoped domains | Lose | Lose | Fail closed |

P020-A **does not expand** permissions.

---

## 2. Domain Centre reliability

| Domain | Centre attribution | Reliable for Centre filter? |
| --- | --- | --- |
| Expense / ExpensePayment / Recurring | `centre` FK + snapshots | Yes |
| Faculty entitlement / payout / agreement | `centre` FK + snapshots | Yes |
| Student `Payment` | No Centre FK; `batch_at_payment` nullable | **No** for historical ownership |
| Fee dues / follow-ups | Via admission/batch — not Payment.centre | **Not** equivalent to Expense Centre contract |
| Receipt `centre_name_snapshot` | Documentary snapshot | Not Payment ownership |

---

## 3. Combined metric availability

| Metric | Director / Admin (org-wide + all module perms) | Membership-scoped FINANCE/Manager | Counsellor / unauthorized | Fallback |
| --- | --- | --- | --- | --- |
| UF-STU-VALID (institute) | Available if payment view | **Unavailable as Centre slice**; do not fake Centre total | Unavailable / hidden | Show separate student section only if role allows **without** claiming Centre ownership |
| UF-EXP-VALID | Available; optional Centre filter | Available for authorized Centres | Unavailable | — |
| UF-FC-VALID | Available; optional Centre filter | Available for authorized Centres | Unavailable | — |
| UF-OUT-VALID | Available when all three module inputs available at **same** institute scope | Available only if student component can be scoped comparably — **typically unavailable** until student Centre contract exists | Unavailable | Suppress combined total; show labelled domain sections |
| UF-DIFF-CO | Same as UF-OUT-VALID + student | Typically **unavailable** for scoped users | Unavailable | Never substitute zero |
| UF-PAY-TOTAL (vendor+reimb+FC) | Available (expense+FC comparable) | Available for intersection of authorized Centres | Unavailable | Student receivables not required |
| UF-DIFF-RP (recv − payables) | Prefer **deferred**; if ever enabled, org-wide only with explicit labels | Unavailable | Unavailable | Prefer separate sections |
| All authorized Centres | Union of membership Centres for expense/FC | Same | N/A | Student still not Centre-sliced |

---

## 4. Cross-Centre security scenarios (synthetic — future acceptance)

| Scenario | Expected |
| --- | --- |
| Director global | Sees institute aggregates for authorized modules; may filter Centres for expense/FC |
| Scoped Admin (if ever membership-only — today Admin is org-wide) | Follow actual role matrix: Admin org-wide |
| Scoped Manager / FINANCE Centre A | Expense/FC Centre A only; student combined Centre total unavailable |
| Counsellor | No unauthorized finance aggregates |
| No membership | Fail closed on Centre-scoped domains |
| Membership revoked | Immediate loss of Centre-scoped data |
| Unauthorized drill-down IDOR | 403 / redirect; no data leakage in HTML/JSON |
| Legacy student without Centre | Do not assign Anantapuramu or any Centre by inference |

---

## 5. UI presentation rule

Where scopes differ: **separate clearly labelled financial sections**. Suppress incompatible combined totals. Never manufacture a unified Centre total. Never use zero for a missing component.

---

## 6. Future schema note

Any student Payment Centre attribution migration / historical reassignment requires **separate architecture authorization** — out of P020-A and not automatic in P020-B*.

**P020-B3:** Student current receivables remain `LEGACY_STUDENT_UNSCOPED`. Vendor / reimbursement / faculty payables remain Centre-scoped. UF-PAY-TOTAL requires compatible expense+faculty Centre populations; never labels student receivables as Centre-specific.

**P020-B4:** Explicit Centre selection makes Centre-sliced student activity/receivables/UF-DIFF-CO **unavailable**. Centre comparison groups by `Centre.pk`. Unauthorized selection and post-revocation access fail closed.
