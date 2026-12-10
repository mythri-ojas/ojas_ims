# P021 Attack Surface Inventory (P021-A → BA)

Generated from live Django URL resolution under `config.settings.test` plus code review. Admin CRUD surfaces summarized; not every admin history/delete path is listed individually.

**P021-BA reconciliation:** see `docs/P021_FINAL_ATTACK_SURFACE_INVENTORY.md` for final consolidated surface table (dashboard authZ gap closed in B2; centre selector remediated in B3; private delivery in B5; headers/logging in B6).

## 1. Authentication endpoints

| Route | Methods | View | Auth | Notes |
| --- | --- | --- | --- | --- |
| `/accounts/login/` | GET/POST | Django `LoginView` | Public | CSRF on POST |
| `/accounts/logout/` | POST | Django logout | Authenticated | CSRF |
| `/accounts/password_change/` | GET/POST | Django | Authenticated | Via `django.contrib.auth.urls` |
| `/accounts/password_reset*` | GET/POST | Django | Public | Present if included by auth URLs |

## 2. Core / Centre

| Route | Mutation | AuthZ |
| --- | --- | --- |
| `/` dashboard | GET filters only | `can_access_operations_dashboard` + domain gates (**F-AUTHZ-01 remediated B2**) |
| `/centres/` … create/edit/deactivate | POST | Centre manage roles |
| `/centres/select/` | POST/GET | `@role_required(can_use_centre_selector)` — **F-AUTHZ-02 remediated (P021-B3)** |
| `/centres/memberships/…` assign/revoke/reactivate | POST | Centre membership manage |
| `/centres/memberships/…/set-default/` | POST | `@role_required(can_use_centre_selector)` + non-leaking membership resolve — **F-AUTHZ-02 remediated (P021-B3)** |

## 3. Operational modules (summary)

| Area | Prefix | Auth pattern |
| --- | --- | --- |
| Enquiries | `/enquiries/` | `@login_required` + enquiry helpers |
| Courses | `/courses/` | course helpers |
| Faculty | `/faculty/` | faculty helpers |
| Batches | `/batches/` | batch helpers; `eligible-faculty` GET |
| Admissions | `/admissions/` | admission helpers (role_required present) |

## 4. Finance — high sensitivity

| Route family | Examples | Mutation | Auth notes |
| --- | --- | --- | --- |
| Unified reports | `/finance/reports/` | GET read-only | Domain OR (`can_view_unified_finance_reports`) |
| Payments | `/finance/admissions/<id>/collect/`, `/finance/payments/<id>/reverse/` | POST | Collect / Director reverse |
| Receipts | `/finance/receipts/<id>/`, `print/`, `pdf/` | GET | View vs print roles; PDF `Cache-Control: private, no-store` |
| Fee change | request/approve/reject | POST | Counsellor request; Admin/Director approve |
| Fee schedules | configure/activate/review | POST | Configure / resolve roles; activation gated |
| Fee follow-ups | create/update/closure/reopen | POST | Follow-up matrices |
| Expenses | CRUD lifecycle + payments + reverse | POST | Expense matrices + Centre scope |
| Attachments | upload/download/remove | POST/GET | Download via `get_scoped_expenses` |
| Categories | create/edit/deactivate | POST | Category manage |
| Recurring | create/edit/pause/resume/skip/generate | POST | Recurring services |
| Faculty compensation | agreements/entitlements/payouts/reports | GET/POST | FC matrices; EX20 |

## 5. Django admin

`/admin/` exposes Users, Centres, memberships, Courses, Faculty, Batches, Enquiries, Admissions, and extensive finance models (Payment, Receipt, FeeSchedule, Expense, Faculty compensation, sequences, etc.).

**Auth:** `is_staff` (+ permissions). Independent of `User.role` business matrices.

## 6. Other

| Surface | Status |
| --- | --- |
| Certificates / reports / audit apps | Installed stubs; no business URLs beyond admin if registered |
| Management commands | **None** under `apps/*/management/commands/` |
| Background jobs | None dedicated found |
| External integrations | Receipt external register verification flag only; CDN assets |
| JSON/AJAX | Sole JSON: `GET /batches/eligible-faculty/` (`can_view_batches`); otherwise form POSTs |

## 7. CSRF / method notes

- Middleware: `CsrfViewMiddleware` enabled.
- Repository search: **no** `csrf_exempt`.
- Financial unsafe operations generally `@require_http_methods(["POST"])` or form POST.
- Unified finance reports and dashboard financial presentation: GET non-mutating (P020).
