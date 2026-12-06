# Unified Finance — Security & Permission Matrix (P020-A / C82)

**Posture:** Server-enforced. Hiding UI ≠ authorization. Read-only unified reporting (FI20). No permission expansion in P020. Preserve P021 security review requirements.

---

## 1. Authentication and transport

| Control | Requirement |
| --- | --- |
| Authentication | `@login_required` on every unified finance view (future) |
| CSRF | Existing POST/CSRF on transaction forms unchanged; unified reports **GET-only** |
| Secrets | No `.env` changes; never log payment payloads / full mobiles |
| Production gates | ISSUANCE / EXTERNAL / fee ACTIVE / MOT remain blocked (FI24–FI25) |

---

## 2. Existing helpers (reuse — do not invent grants)

| Capability | Helper / roles (inspect `common/permissions.py`) |
| --- | --- |
| View payments / dashboard finance | `can_view_payment_details` / `can_view_dashboard_finance` — `PAYMENT_VIEW_ROLES` |
| Collect payments | `can_collect_payments` — Admin/Director/Finance |
| Fee dues | `can_view_fee_dues` |
| Fee follow-ups | `can_view_fee_followups` (+ history helpers) |
| Expenses | `can_view_expenses` (+ manage/approve/pay helpers as today) |
| Faculty compensation reports | `can_view_faculty_compensation_reports` |
| Centres | `can_view_centres` / manage / memberships; `user_has_org_wide_centre_access` |

Unified layer must **AND** module permission with Centre scope for each component metric.

---

## 3. Unified metric access matrix

| Metric family | Required module permission | Centre rule |
| --- | --- | --- |
| Student collections / receivables / dues actions | Payment and/or fee-dues flags as today | FI17 — no inferred Centre; combined Centre totals restricted |
| Ordinary expense metrics | `can_view_expenses` | Membership or org-wide before aggregation |
| Faculty metrics | FC report/view flags | Membership or org-wide before aggregation |
| UF-OUT-VALID / UF-DIFF-CO | **All** component permissions | Compatibility matrix; else unavailable |
| UF-PAY-TOTAL | Expense + FC permissions for included parts | Comparable Centres only |
| Action centre tiles | Per destination module permission | Hide unauthorized tiles entirely |

Counsellor and other roles: only what existing helpers already allow.

---

## 4. Aggregate and IDOR protections

- Authorize scope before aggregation (FI16).  
- Unauthorized aggregate → unavailable/hidden, **not zero** (FI18).  
- Drill-down query params cannot widen Centre or lifecycle beyond caller rights.  
- Object-level checks on register/detail views remain mandatory.  
- No financial JSON/HTML embedded for unauthorized metrics.  
- Escape all output in templates.  
- Safe allow-listed filters only.

---

## 5. Cross-module financial access

Viewing the unified overview does not grant write access to payments, expenses, or payouts.  
Deep links open existing authorized destinations only.  
Faculty and expense money never share transaction tables (EX20).

---

## 6. Production / operational safety

| Gate | Unified reporting impact |
| --- | --- |
| MOT ISSUANCE False | No change; receipts remain gated |
| EXTERNAL False | Preserved |
| VOID True (base) | Preserved; tests may override |
| SYNTHETIC False (base) | Preserved; tests may override |
| Fee schedule ACTIVE activation blocked | Preserved |
| Neon / `.env` | Not accessed in P020-A |

---

## 7. Acceptance (architecture)

| Check | Result |
| --- | --- |
| No new role grants proposed in P020-A | Pass |
| Fail-closed Centre + module rules documented | Pass |
| Read-only GET reporting specified | Pass |
| P021 review still required before production | Pass |
| P020-B1 foundation enforces auth-before-aggregation (C84–C85) | Pass |
| P020-B1 no new views/URLs/grants | Pass |
| P020-B3 balance metrics reuse domain permissions; UF-PAY-TOTAL fail-closed (C88–C89) | Pass |
| P020-B3 no new views/URLs/grants; read-only | Pass |
| P020-B4 Centre selection unauthorized → denied; no global fallback (C90–C91) | Pass |
| P020-B4 Centre-sliced student unavailable; comparison omits unauthorized rows | Pass |
