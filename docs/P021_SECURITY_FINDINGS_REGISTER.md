# P021 Security Findings Register (P021-A / C98 → P021-BA / C111)

Consolidated authoritative narrative: `docs/P021_CONSOLIDATED_SECURITY_FINDINGS_REGISTER.md`.

Status values track remediation through B1–BA. Infrastructure-dependent items may remain PENDING while application remediation is DONE.

Severity: Critical · High · Medium · Low · Informational.

## Confirmed / missing-control findings

| ID | Title | Sev | Type | Module | Evidence | Recommended phase |
| --- | --- | --- | --- | --- | --- | --- |
| F-AUTHZ-01 | Dashboard is login-only; any authenticated role can open Operations Dashboard and see candidate names/mobiles in KPI tables | **High** | **Remediated and verified (P021-B2)** — `can_access_operations_dashboard` + domain-gated KPI/PII assembly | `apps/core/views.py` / `dashboard.py` | B2 acceptance + browser | P021-B2 DONE |
| F-ADM-01 | Django admin grants staff users broad financial model access independent of `User.role` matrices | **High** | **Remediated and verified (P021-B2)** — finance ModelAdmins require matching business view helpers; add/delete remain False. Broader DB immutability remains B4 | `/admin/finance/*` | B2 admin tests | P021-B2 DONE (B4 residual integrity) |
| F-FIN-01 | Model `save()` protections do not cover `QuerySet.update` / raw SQL / admin edits (documented in models) | **High** | **Partially remediated (P021-B4)** — ExpensePayment save freeze + CheckConstraint; finance admin change denied; QuerySet.update/raw SQL/DBA residual remains | `apps/finance/models.py` / admin | B4 unit/acceptance | P021-B4 PARTIAL |
| F-AUTH-01 | No login rate limiting / lockout / MFA | **Medium** | **Remediated (P021-B1)** — DB `LoginThrottle` (5/15m username; client abuse cap; no permanent lockout; MFA still deferred) | `/accounts/login/` + admin login | `apps/accounts/login_throttle.py`; B1 acceptance | P021-B1 DONE |
| F-SESS-01 | Session security relies on Django defaults in base; only production sets Secure cookies; rotation-on-login not explicitly verified | **Medium** | **Remediated (P021-B1)** — HttpOnly/SameSite/AGE in base; idle 30m + absolute 12h middleware; login rotation verified; Secure remains production | `config/settings/*` + `AuthenticationSessionMiddleware` | B1 unit/acceptance | P021-B1 DONE |
| F-AUD-01 | Central `audit` app is stub; enquiry writes historically not fully audited; no immutable centralized security event log | **Medium** | Missing control | `apps/audit` | Empty/stub app; domain histories partial | P021-B6 (design) / later |
| F-FILE-01 | Private attachments use local filesystem under `MEDIA_ROOT/private`; durable private object storage not production-ready | **High** (prod) | **Partially remediated (P021-B5)** — app-level private delivery/url rejection/validation hardened; durable production object storage remains PENDING ops | `private_storage.py` | Render ephemeral disk; production blocker | P021-B5 app DONE; prod storage PENDING |
| F-FILE-02 | Attachment download authorizes via scoped expense queryset but response may omit explicit no-store Cache-Control (receipts set it) | **Low** | **Remediated and verified (P021-B5)** — `confidential_delivery` applies `private, no-store` + nosniff to attachment downloads and receipt HTML/print/PDF | `expense_attachment_download` + receipt views | B5 unit/acceptance/browser | P021-B5 DONE |
| F-HDR-01 | No Content-Security-Policy; Bootstrap/Icons loaded from jsDelivr CDN | **Medium** | **Partially remediated (P021-B6)** — production `Content-Security-Policy-Report-Only` staged; CDN + inline shell remain (P8); enforcement deferred | `templates/layouts/base.html`, settings | B6 CSP-RO | P021-B6 PARTIAL (CDN/P8 residual) |
| F-HDR-02 | Production settings enable SSL redirect and secure cookies but do not set `SECURE_HSTS_*` | **Low** | **Remediated at application config (P021-B6)** — `SECURE_HSTS_SECONDS` default 300; includeSubDomains/preload False; deployed HTTPS verification PENDING | `config/settings/production.py` | B6 unit/acceptance | P021-B6 app DONE; deploy verify PENDING |
| F-ENQ-01 | Enquiry code allocation uses Max+1 pattern (collision under concurrency) | **Medium** | Confirmed integrity risk | Enquiry create | Guidelines note unique constraint races | P021-B4 (if in scope) / backlog |
| F-DEP-01 | Continuous CVE monitoring process not established (point-in-time pip-audit was clean) | **Medium** | Process gap — B6 re-ran pip_audit (clean) but continuous monitoring still needed | `requirements/*.txt` | B6 pip_audit clean; monitoring still needed | P021-B6 residual process |
| F-PG-01 | PostgreSQL concurrency / EXPLAIN / isolation for financial locks not verified against Neon | **High** (prod readiness) | **OPEN** — no isolated PostgreSQL in B4; SQLite sequential tests only; Neon access forbidden | Finance services | `P021_B4_POSTGRESQL_CONCURRENCY_VERIFICATION.md` | P021-B4 OPEN / infra — future PG verification |
| F-OBJ-01 | Residual IDOR review needed across all `<int:pk>` finance/expense/FC routes for centre + domain consistency | **Medium** | **Remediated and verified (P021-B3)** for Centre-attributed expense/FC/recurring object routes (scoped QS). Student Payment/Receipt Centre-sliced object isolation remains unavailable under FI17 (no Centre FK; no backfill) | Expense / recurring / FC views | B2 + B3 object tests | P021-B3 DONE (FI17 residual accepted limitation) |
| F-LOG-01 | No project `LOGGING` configuration; sensitive logging minimization is guideline-level only | **Low** | **Remediated at application config (P021-B6)** — explicit `LOGGING`, ojasims.* loggers, redaction filter, security event helpers; production log shipping/monitoring PENDING | settings + `common/security_logging.py` | B6 unit/acceptance | P021-B5/B6 app DONE; ops shipping PENDING |
| F-AUTHZ-02 | `centre_select` / `centre_membership_set_default` are `@login_required` without a dedicated role helper (centre scope enforced in service/view) | **Low** | **Remediated and verified (P021-B3)** — `@role_required(can_use_centre_selector)`; set-default uses non-leaking membership resolution | `apps/core/centre_membership_views.py` | B3 unit/acceptance | P021-B3 DONE |
| F-FIN-02 | `create_official_receipt` does not re-check issuance env gates internally (callers: `record_payment` + tests) | **Informational** | **Remediated and verified (P021-B4)** — helper enforces `receipt_issuance_is_active()` before MOT allocation | `apps/finance/services.py` | B4 receipt gating tests | P021-B4 DONE |

## Verified positive controls (not findings)

| Control | Evidence |
| --- | --- |
| CSRF middleware enabled; no `csrf_exempt` | settings + repo search |
| No `mark_safe` / `\|safe` hits in app search | repo search |
| No application `RawSQL` / `cursor.execute` hits | repo search (`cursor.execute` only in verification scripts) |
| Production app `.objects.update` limited | `centre_memberships.py` default-clearing; financial updates are service-path |
| Receipt HTML/print/PDF + attachment download `Cache-Control: private, no-store` | `confidential_delivery.py` (P021-B5) |
| No app management commands under `apps/*/management/commands/` | route/inventory audit |
| Sole JSON endpoint | `GET /batches/eligible-faculty/` role-gated |
| Receipt issuance fail-closed defaults | `RECEIPT_ISSUANCE_ENABLED=False`, external False |
| Upload allowlist + size caps + content sniff + extension match | base settings + `validate_attachment_upload` |
| Private storage `base_url=""` and `.url` raises | `private_storage.py` (P021-B5) |
| Financial services use `transaction.atomic` + `select_for_update` | expense/payment/FC modules |
| Unified reports read-only + domain isolation | P020-BA |
| Centre revocation fail-closed | P020 tests |
| Admissions list uses `role_required(can_view_admissions)` | `admissions/views.py` (guidelines partially stale) |

## Suspected (not confirmed vulnerabilities)

| ID | Note |
| --- | --- |
| S-1 | Password reset email delivery / token security depends on email backend configuration (not production-verified) |
| S-2 | Host header / `ALLOWED_HOSTS` empty default fails closed only if env set correctly on Render |
| S-3 | Chart/report leakage regressions if future metrics skip envelopes |

## Deferred / N/A

UF-DIFF-RP, historical as-of, student Centre backfill, exports, GL/bank/P&L, MFA/IdP (not introduced in A).
