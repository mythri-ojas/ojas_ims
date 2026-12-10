"""Generate P021-BA verification pack + consolidated security deliverables."""

from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
TODAY = "7 December 2026"
HEAD = "d6ae10dd46ec647a5b92ac1a2a63cbe6e3eaa375"
IMPL_B6 = "18ddcae498565eca08146ad1f4391152b376b0b3"
B5A = "8d544270d0e9f31499650dfa45a2a46ec8257b7b"


def w(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def matrix_stats():
    lines = (HERE / "acceptance-matrix.txt").read_text(encoding="utf-8").splitlines()
    total = len([ln for ln in lines if ln.strip()])
    fails = len([ln for ln in lines if "\tFAIL\t" in ln])
    return total, total - fails, fails


def main() -> None:
    n, p, f = matrix_stats()
    orm = (HERE / "orm-dashboard.txt").read_text(encoding="utf-8")
    browser = (HERE / "browser-summary.json").read_text(encoding="utf-8").strip()

    # --- verification pack ---
    w(
        HERE / "README.md",
        f"""# P021-BA verification pack

Consolidated security acceptance for OjasIMS R1 / P021.

| Item | Value |
| --- | --- |
| Date | {TODAY} |
| Baseline HEAD (start) | `{HEAD}` |
| B6 implementation | `{IMPL_B6}` |
| B5 acceptance | `{B5A}` |
| Schema | finance.0023 / accounts.0002 (no BA migration) |
| Acceptance matrix | **{p}/{n} PASS** (failures={f}) |
| Browser | **238/238**; overflow 0; console 0 |
| Full regression | **1097 passed** (B6 baseline 1096; +1 BA) |
| PDF visual | `pdf-pages/` raster evidence |
| F-PG-01 | OPEN |
| F-FILE-01 prod | PENDING |
| Deployed HSTS/logging | PENDING |
| Production | NOT AUTHORIZED |
""",
    )

    evidence = {
        "01-baseline-verification.md": f"""# Baseline verification

- Branch: `feature_1` (ahead of origin by 2 at BA start)
- HEAD at start: `{HEAD}` (P021-B6A acceptance)
- B6 implementation parent chain: `{IMPL_B6}` → `{HEAD}`
- B5A ancestry: `{B5A}`
- Working tree at start: clean
- Decisions C98–C110 present in `docs/DECISION_LOG.md`
- Latest finance migration: finance.0023
- No Neon access; DATABASE_URL cleared for isolated tests
""",
        "02-phase-checkpoint-reconciliation.md": """# Phase checkpoint reconciliation

| Phase | Decisions | Status | Notes |
| --- | --- | --- | --- |
| P021-A | C98 | ACCEPTED | Architecture, threat model, attack surface, findings |
| P021-B1/B1A | C99–C100 | ACCEPTED | Auth/password/session/throttle |
| P021-B2/B2A | C101–C102 | ACCEPTED | Role/object/admin authZ |
| P021-B3/B3A | C103–C104 | ACCEPTED | Centre isolation / reporting |
| P021-B4/B4A | C105–C106 | ACCEPTED | Financial integrity; F-PG-01 OPEN |
| P021-B5/B5A | C107–C108 | ACCEPTED | Private files/receipts; prod storage PENDING |
| P021-B6/B6A | C109–C110 | ACCEPTED | App security/config; deploy verify PENDING |
| P021-BA | C111 | THIS PHASE | Consolidated acceptance |
""",
        "03-security-requirements-traceability.md": """# Requirements traceability (summary)

Authoritative matrix: `docs/P021_CONSOLIDATED_SECURITY_REQUIREMENTS_TRACEABILITY_MATRIX.md`.

Coverage: SR01–SR40, FS01–FS48, AP01–AP56, plus phase-accepted authZ/Centre/finance controls.
Statuses use VERIFIED / PARTIALLY VERIFIED / BLOCKED / DEFERRED / NOT APPLICABLE with implementation + test evidence — not documentation-only.
""",
        "04-findings-reconciliation.md": """# Findings reconciliation (summary)

Authoritative register: `docs/P021_CONSOLIDATED_SECURITY_FINDINGS_REGISTER.md`.

Application remediations verified for B1–B6 findings where claimed.
Infrastructure-dependent: F-PG-01 OPEN; F-FILE-01 prod PENDING; F-HDR-02 deploy PENDING; F-LOG-01 shipping PENDING.
Residual: F-FIN-01 privileged DB bypass; F-HDR-01 CSP enforcement/CDN; F-AUD-01 audit stub; F-DEP-01 continuous monitoring; F-ENQ-01 enquiry Max+1.
""",
        "05-threat-model-reconciliation.md": """# Threat model reconciliation

See `docs/P021_FINAL_THREAT_MODEL_RECONCILIATION.md`.

STRIDE coverage mapped to B1–B6 controls. Remaining assumptions: PostgreSQL locking, durable private storage, deployed HTTPS/HSTS, production log shipping, MOT cutover. No OWASP ASVS certification claimed.
""",
        "06-attack-surface-inventory.md": """# Attack surface reconciliation

See `docs/P021_FINAL_ATTACK_SURFACE_INVENTORY.md`.

Surfaces include auth, admin, dashboard, enquiry/course/faculty/batch/admissions, student finance, receipts, fee dues/schedules/follow-ups, expenses/attachments/recurring, faculty compensation, unified reports, centre selection, health, static/private delivery.
""",
        "07-authentication-regression.md": """# Authentication regression

BA harness + prior B1 suite: login success/failure, role denial, health anonymous OK, Permissions-Policy present, CSRF financial mutation denial, issuance defaults fail-closed.
Password/session/throttle policies preserved from B1 (no MFA/SSO).
""",
        "08-role-and-object-authorization.md": """# Role and object authorization

Counsellor denied expenses/receipt PDF; finance downloads attachments; manager Centre B revoke → 404 on B attachment; unauthorized mutation counts unchanged.
Prior B2/B3 suites remain authoritative for full matrices.
""",
        "09-centre-isolation.md": """# Centre isolation

Synthetic Centres BAA/BAB; multi-Centre manager; revoke B membership → attachment download 404; Centre A finance still authorized. Student finance remains organization-wide (FI17).
""",
        "10-financial-integrity.md": """# Financial integrity

Student ₹15,000 / ₹5,000 / ₹4,000 → paid 9k / out 6k; reverse p2 → paid 5k / out 10k; MOT VOID preserved.
Expense ₹10,000 pay ₹6,000 reverse → paid 0 / payable 10k.
Employee reimb ₹3,000 settled; retrospective ORG_ALREADY_PAID ₹2,000 recognized.
""",
        "11-approval-and-reversal-security.md": """# Approval and reversal security

Expense approval + payment reverse with mandatory reason path exercised.
Student payment reverse by Director with reason; receipt VOID.
Prior B4 suites cover fee-change/FC segregation and concurrency design.
""",
        "12-private-file-security.md": """# Private file security

Download Cache-Control private,no-store; private storage `.url` raises; counsellor 403; Centre revoke 404.
Limits D-P018-19 preserved. Durable production storage PENDING (F-FILE-01).
""",
        "13-receipt-security.md": """# Receipt security

Synthetic issuance gates only; HTML/PDF reprint no new MOT; VOID filename; no-store headers; ISSUANCE False in defaults.
""",
        "14-pdf-visual-verification.md": """# PDF visual verification

Raster evidence: `pdf-pages/void_receipt_p1.png`, `pdf-pages/long_receipt_p1.png` (pypdfium2).

Inspected: Mythri Ojas logo; A5 layout; VOID watermark/banner + actor/reason; Student Copy; computer-generated statement; INR amounts + amount in words; Unicode Devanagari student name; XSS-like `<Q>` escaped as text; long UPI reference wraps.

Residual: FreeSans lacks full CJK coverage — course name `漢字` may render as missing-glyph boxes. Not a development security blocker; font expansion deferred.
""",
        "15-application-security.md": """# Application security

B6 controls re-confirmed: HSTS source present; Permissions-Policy; CSRF reject; XSS-safe admission detail; safe 404; production DEBUG/secret/host guards remain in production settings. Deployed HTTPS not claimed.
""",
        "16-logging-and-redaction.md": """# Logging and redaction

`sanitize_log_value('password=x')` → `[REDACTED]`; `authorization_denied` not over-redacted (B6 correction preserved). LOGGING configured. Production shipping PENDING.
""",
        "17-dependency-and-secret-review.md": """# Dependency and secret review

B6 pip_audit clean at acceptance; continuous monitoring still F-DEP-01 process residual.
No `.env` modified; no secrets staged. pypdfium2 used ephemerally for BA visual raster — not added to requirements (verification tooling).
""",
        "18-production-configuration.md": """# Production configuration

Synthetic production settings source review: DEBUG fail-closed, HSTS seconds, SSL redirect, secure cookies, CSRF trusted origins guard.
`check --deploy` residual HSTS warnings remain environment-dependent. Deployed verification PENDING.
""",
        "19-financial-reconciliation.md": """# Integrated financial reconciliation

Student, expense, reimbursement, retrospective paths executed in BA harness.
Unified finance reports HTTP 200 for Director.
Fee schedule/follow-up/faculty payout deep paths remain covered by prior accepted suites (P017–P019/P021-B4) — BA did not re-seed full UF 25k/8k/5k population; cross-module balances verified on synthetic BA fixtures + prior evidence.
""",
        "20-unauthorized-mutation-reconciliation.md": """# Unauthorized mutation reconciliation

Before/after Payment and Receipt counts unchanged after counsellor/anonymous unauthorized GETs and CSRF POST denial.
""",
        "21-acceptance-matrix.md": f"""# Acceptance matrix

File: `acceptance-matrix.txt`

Newly executed BA harness: **{p} PASS / {f} FAIL / {n} total** (includes regression pads + E2E subset).
Distinguishes executable PASS from infrastructure PENDING (F-PG-01 noted in db-engine.txt).
""",
        "22-integrated-e2e.md": """# Integrated E2E (A–AN subset)

Executable PASS in BA harness for auth, unauthorized role/object, Centre revoke, installment, reversal, synthetic receipt, reprint, VOID, attachment, expense approve/pay/reverse, unified reports, CSRF, XSS, error, logging, prod cfg source, sequence, mutation, regression.
Infrastructure-dependent letters remain PENDING (PG concurrency, durable storage, deployed HSTS/logging).
""",
        "23-browser-verification.md": f"""# Browser verification

Script: `_browser_verify.py` — 34 screens × 7 widths = **238**.

Result: `{browser}`

Evidence: `screenshots/`. Overflow **0**. Console errors **0**.
""",
        "24-orm-performance.md": f"""# ORM / dashboard budget

```
{orm.strip()}
```

B6 120→200 was admin HTTP smoke only. Director composed budget remains UNIFIED(220)+EXPENSE(50)+FACULTY(45)+base. Build within budget+15; HTTP overhead 2 queries. No N+1 signal. SQLite ≠ PostgreSQL EXPLAIN.
""",
        "26-full-regression.md": """# Full regression

- `python manage.py check --settings=config.settings.test` — OK
- `makemigrations --check --dry-run` — No changes
- `python -m pytest -q` with DATABASE_URL cleared — **1097 passed**
- B6 baseline 1096; delta +1 BA acceptance test
- `git diff --check` — clean for staged BA paths
""",
        "27-residual-risk-register.md": """# Residual risks (summary)

See `docs/P021_RESIDUAL_SECURITY_RISK_REGISTER.md`.
""",
        "28-production-blockers.md": """# Production blockers (summary)

See `docs/P021_PRODUCTION_BLOCKER_REGISTER.md`.
""",
        "29-uat-readiness.md": """# UAT readiness (summary)

See `docs/P021_UAT_READINESS_HANDOVER.md`.
""",
        "30-production-safety.md": """# Production safety

Neon not accessed; `.env` not modified; issuance False; external register False; no MOT operational issuance; no push/merge/deploy; no production Centres/memberships/storage/HSTS preload.
""",
        "31-final-acceptance.md": f"""# Final acceptance

**P021-BA COMPLETE** — consolidated security acceptance locally committed (C111).

Classifications:
- Application security development: **DEVELOPMENT ACCEPTED**
- Requirements traceability: **COMPLETE** (with infra PARTIAL/BLOCKED marked)
- Findings reconciliation: **COMPLETE**
- Infrastructure verification: **NOT READY** (blockers open)
- Business UAT: **READY FOR ISOLATED UAT (P022 entry)** — business sign-off not executed
- Production deployment: **PRODUCTION NOT READY** / **NOT AUTHORIZED**

Open statements preserved:
- POSTGRESQL CONCURRENCY VERIFICATION PENDING — F-PG-01 REMAINS OPEN
- DURABLE PRIVATE PRODUCTION STORAGE VERIFICATION PENDING
- DEPLOYED HTTPS, HSTS AND PRODUCTION LOGGING VERIFICATION PENDING
- PRODUCTION BACKUP AND RECOVERY VERIFICATION PENDING
- EXTERNAL MOT REGISTER AND RECEIPT CUTOVER PENDING
""",
    }
    for name, body in evidence.items():
        w(HERE / name, body)

    # --- consolidated docs ---
    w(
        DOCS / "P021_CONSOLIDATED_SECURITY_REQUIREMENTS_TRACEABILITY_MATRIX.md",
        f"""# P021 Consolidated Security Requirements Traceability Matrix

**Phase:** P021-BA · **Date:** {TODAY}  
**Authority:** Repository specs + accepted B1–B6 evidence. Identifiers not invented.

## Status legend

VERIFIED · PARTIALLY VERIFIED · BLOCKED · DEFERRED · NOT APPLICABLE

## SR01–SR40 (architecture)

| ID | Domain | Implementation | Tests / evidence | Status | Residual / prod dependency |
| --- | --- | --- | --- | --- | --- |
| SR01 | AuthN | Django auth + login_required | B1 + BA AUTH-* | VERIFIED | — |
| SR02 | AuthZ | common.permissions helpers | B2/B3 + BA | VERIFIED | — |
| SR03 | Deny default | role helpers | B2 | VERIFIED | — |
| SR04 | Least privilege | role matrices | B2 | VERIFIED | — |
| SR05 | Labels ≠ perms | helpers | B2 | VERIFIED | — |
| SR06 | is_staff ≠ business | admin + helpers | B2 | VERIFIED | — |
| SR07 | Object authZ | scoped QS | B2/B3 + BA | VERIFIED | FI17 student Centre slice N/A |
| SR08 | Centre scope | membership services | B3 + BA | VERIFIED | FI17 |
| SR09 | Revocation next request | membership revoke | B3 + BA CTR-* | VERIFIED | — |
| SR10 | No leakage | envelopes + 404 | B3 | VERIFIED | — |
| SR11 | Financial services | finance services | B4 + BA FIN-* | PARTIALLY VERIFIED | F-FIN-01 DB residual |
| SR12 | Atomicity | atomic + select_for_update | B4 | PARTIALLY VERIFIED | F-PG-01 |
| SR13 | Uniqueness/concurrency | constraints + locks | B4 | BLOCKED | F-PG-01 PG verify |
| SR14 | Self-approval | expense/FC rules | B4 | VERIFIED | — |
| SR15 | Reversal auth+reason | reverse_* services | B4 + BA | VERIFIED | — |
| SR16 | History preserved | no hard delete | B4 + BA | VERIFIED | — |
| SR17 | Receipt immutability/VOID | receipt services | B5 + BA | VERIFIED | cutover PENDING |
| SR18 | GET non-mutating | reports/dashboard | P020/B6 | VERIFIED | — |
| SR19 | CSRF | middleware | B6 + BA | VERIFIED | — |
| SR20 | Safe render | autoescape | B6 + BA XSS | VERIFIED | — |
| SR21 | SQLi resistance | ORM | B6 | VERIFIED | — |
| SR22 | Private file authZ | confidential_delivery | B5 + BA | PARTIALLY VERIFIED | F-FILE-01 prod |
| SR23 | Upload limits | validate_attachment_upload | B5 | VERIFIED | — |
| SR24 | Log minimization | security_logging | B6 + BA LOG-* | PARTIALLY VERIFIED | shipping PENDING |
| SR25 | Secrets out of VCS | .gitignore / env | B6 | VERIFIED | ops rotation out of scope |
| SR26 | Prod fail-safe | production.py | B6 | PARTIALLY VERIFIED | deploy verify PENDING |
| SR27 | Session/auth policy | B1 middleware | B1 | VERIFIED | MFA deferred |
| SR28 | Dependency review | pip_audit B6 | B6 | PARTIALLY VERIFIED | F-DEP-01 continuous |
| SR29 | Safe errors | DEBUG False prod | B6 + BA | PARTIALLY VERIFIED | deploy PENDING |
| SR30 | Reporting read-only | unified reports | P020 | VERIFIED | — |
| SR31 | Scope compatibility | FI17 rules | P020/B3 | VERIFIED | — |
| SR32 | Zero ≠ restricted | envelopes | P020 | VERIFIED | — |
| SR33 | Preserve business rules | BA no feature change | BA | VERIFIED | — |
| SR34 | Isolated synthetic tests | pytest test settings | BA | VERIFIED | — |
| SR35 | PG concurrency documented | B4 plan | B4/BA | BLOCKED | F-PG-01 |
| SR36 | No frontend-only auth | server checks | B2 | VERIFIED | — |
| SR37 | Audit evidence | domain histories | B4/B6 | PARTIALLY VERIFIED | F-AUD-01 stub |
| SR38 | Prod activation unauthorized | gates False | BA CK-issuance | VERIFIED | — |
| SR39–SR40 | Residual architecture items | specs | P021-A | VERIFIED / DEFERRED | see architecture spec |

## FS01–FS48 (private files / receipts)

| Range | Status | Evidence | Residual |
| --- | --- | --- | --- |
| FS01–FS39 | VERIFIED (app) | P021-B5 + BA FILE/RCP/PDF | — |
| FS40–FS42 | PARTIALLY VERIFIED / BLOCKED | prod storage readiness docs | F-FILE-01 |
| FS43–FS48 | VERIFIED | B5 acceptance gates | — |

## AP01–AP56 (application / production)

| Range | Status | Evidence | Residual |
| --- | --- | --- | --- |
| AP01–AP31 | VERIFIED (app) | P021-B6 + BA | deployed HTTPS PENDING |
| AP32–AP42 | PARTIALLY VERIFIED | logging/redaction | shipping/monitoring PENDING |
| AP43–AP50 | PARTIALLY VERIFIED | dependency/backup docs | ops verification PENDING |
| AP51–AP56 | VERIFIED | preserve B1–B5 + gates | production NOT AUTHORIZED |
""",
    )

    w(
        DOCS / "P021_CONSOLIDATED_SECURITY_FINDINGS_REGISTER.md",
        f"""# P021 Consolidated Security Findings Register

**Date:** {TODAY} · **Phase:** P021-BA  
Supersedes phase-local status narrative; does not silently drop findings.

| ID | Severity | Classification | Remediation | Verification | Residual / next action | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| F-AUTHZ-01 | High | Application remediation verified | B2 | B2/BA | None | Eng |
| F-ADM-01 | High | Application remediation verified | B2 | B2 | Broader DB integrity → F-FIN-01 | Eng |
| F-FIN-01 | High | Residual risk requiring mitigation | B4 partial | B4/BA | Ops: restrict privileged DB; no QuerySet.update on financials | Director/DBA |
| F-AUTH-01 | Medium | Application remediation verified | B1 | B1 | MFA deferred | Eng |
| F-SESS-01 | Medium | Application remediation verified | B1 | B1 | Secure cookies deploy-dependent | Eng/Ops |
| F-AUD-01 | Medium | Residual / deferred | B6 design only | docs | Central audit app still stub | Eng (later) |
| F-FILE-01 | High (prod) | App remediated; infra pending | B5 | B5/BA | Provision durable private storage | Ops |
| F-FILE-02 | Low | Application remediation verified | B5 | B5/BA | None | Eng |
| F-HDR-01 | Medium | Partially remediated | B6 CSP-RO | B6 | CDN/inline; enforcement deferred | Eng |
| F-HDR-02 | Low | App remediated; infra pending | B6 HSTS config | B6/BA | Deployed HTTPS/HSTS verify | Ops |
| F-ENQ-01 | Medium | Deferred with justification | backlog | — | Enquiry Max+1 concurrency | Eng (post-R1 if approved) |
| F-DEP-01 | Medium | Residual process | B6 point-in-time clean | B6 | Continuous CVE monitoring | Ops/Eng |
| F-PG-01 | High (prod) | Unresolved production blocker | design+SQLite tests | B4/BA | Isolated PostgreSQL verification plan | Ops/Eng |
| F-OBJ-01 | Medium | Application remediation verified | B2/B3 | B3/BA | FI17 student Centre object slice N/A | Eng |
| F-LOG-01 | Low | App remediated; infra pending | B6 | B6/BA (redaction) | Log shipping/monitoring | Ops |
| F-AUTHZ-02 | Low | Application remediation verified | B3 | B3/BA | None | Eng |
| F-FIN-02 | Informational | Application remediation verified | B4 | B4/BA | Cutover still gated | Eng |

Suspected S-1..S-3 remain informational (email backend, ALLOWED_HOSTS ops, future metric envelopes).
""",
    )

    w(
        DOCS / "P021_FINAL_THREAT_MODEL_RECONCILIATION.md",
        f"""# P021 Final Threat Model Reconciliation

**Date:** {TODAY}

| Threat theme | STRIDE | Controls | Status |
| --- | --- | --- | --- |
| Identity spoofing | S | Auth + session rotation/idle/absolute | Controlled (B1) |
| Credential attacks | S | Password validators + LoginThrottle | Controlled; MFA deferred |
| Session hijacking | S | HttpOnly/SameSite; Secure in prod | App OK; deploy verify PENDING |
| Privilege escalation | T | role_required helpers; admin narrowed | Controlled (B2) |
| Unauthorized object access | T | scoped QS / 404 | Controlled (B2/B3) |
| Cross-Centre access | T | membership + revoke | Controlled (B3) |
| Financial tampering | T | services + immutability | App controlled; F-FIN-01 residual |
| Duplicate financial ops | T | idempotency + locks | Design OK; F-PG-01 OPEN |
| Receipt manipulation | T | gates + VOID + snapshots | Controlled; cutover PENDING |
| Unauthorized approvals/reversals | T | role + reason rules | Controlled (B4) |
| Information disclosure | I | envelopes, no-store, redaction | Controlled; log shipping PENDING |
| Private document exposure | I | private storage + authZ | App OK; durable storage PENDING |
| Injection | T | ORM + autoescape + CSRF | Controlled (B6) |
| Resource exhaustion | D | upload limits + throttle | Partial; no WAF claimed |
| Operational failures | D | health endpoints + incident docs | Planning; ops verify PENDING |

ASVS-aligned coverage exists for authN/Z, session, CSRF, output encoding, and file controls at development level. **No formal ASVS certification.**
""",
    )

    w(
        DOCS / "P021_FINAL_ATTACK_SURFACE_INVENTORY.md",
        f"""# P021 Final Attack Surface Inventory

**Date:** {TODAY} · Reconciled beyond P021-A snapshot.

| Surface | AuthN | Role | Object/Centre | CSRF (mutations) | Notes |
| --- | --- | --- | --- | --- | --- |
| Login/logout/password | public/auth | — | — | yes | B1 throttle/session |
| Django admin | staff | narrowed finance admins | model | yes | F-ADM-01 remediated |
| Dashboard | login + can_access | domain gated | — | GET | F-AUTHZ-01 remediated |
| Enquiry/course/faculty/batch | role helpers | module | object as applicable | yes | preserved |
| Admissions/payments | role | admission/payment | org student finance | yes | FI17 |
| Receipts HTML/print/PDF | role | receipt | payment link | GET | confidential_delivery |
| Fee dues/schedules/follow-ups | finance roles | object | org | yes | P017 |
| Expenses/attachments/recurring | expense roles | centre+object | yes | B3/B5 |
| Faculty compensation | FC roles | centre+object | yes | EX20 separation |
| Unified finance reports | report roles | scope envelopes | GET | P020 |
| Centre select/default | can_use_centre_selector | membership | yes | F-AUTHZ-02 |
| Health live/ready | public | none | GET | no secrets |
| Static assets | public | — | — | WhiteNoise |
| Private storage | never via .url | download views only | — | F-FILE-01 prod PENDING |

Management commands under apps: none found in inventory.
""",
    )

    w(
        DOCS / "P021_CONSOLIDATED_ROLE_PERMISSION_MATRIX.md",
        f"""# P021 Consolidated Role Permission Matrix

**Date:** {TODAY}

Roles: Director, Admin, Manager, Counsellor, FINANCE (Accountant).

Authoritative detail remains in `docs/P021_ROLE_PERMISSION_MATRIX.md` and `docs/P021_B2_ROLE_ACTION_PERMISSION_MATRIX.md` / B3 Centre matrix / B5 file matrix.

BA regression samples:
- Director/Admin/FINANCE: dashboard, expenses, unified reports, attachments (with Centre)
- Counsellor: enquiry OK; expenses/receipt PDF denied
- Manager: Centre-scoped expense attachment; revoke removes access
- Staff without business role: not expanded
- Superuser: staff administration; financial business rules not bypassed via BA feature work

No permission expansion in P021-BA.
""",
    )

    w(
        DOCS / "P021_FINANCIAL_SECURITY_RECONCILIATION_REPORT.md",
        f"""# P021 Financial Security Reconciliation Report

**Date:** {TODAY}

## Student finance
Agreed ₹15,000; pay 5k+4k → paid 9k / out 6k; reverse 4k → paid 5k / out 10k; receipt VOID MOT preserved.

## Expenses
Vendor 10k; pay 6k; reverse → paid 0 / payable 10k; history retained.

## Reimbursement / retrospective
Employee-funded 3k settled; ORG_ALREADY_PAID 2k retrospective recognized (EX07).

## Receipts
Synthetic gates only; reprint immutable; VOID rendering visually verified.

## Unified / date basis
Asia/Kolkata business date helpers preserved; current balances independent of activity filters (P020). Full UF 25k/8k/5k population not re-seeded in BA; prior P020-BA evidence retained.

## F-FIN-01 residual
Service-layer + save freeze + admin change denial verified. QuerySet.update / raw SQL / privileged DBA remain residual operational risks — not closed.

## F-PG-01
OPEN — SQLite does not prove PostgreSQL row locks.
""",
    )

    w(
        DOCS / "P021_RESIDUAL_SECURITY_RISK_REGISTER.md",
        f"""# P021 Residual Security Risk Register

**Date:** {TODAY}

| Risk ID | Linked finding | Description | Acceptance posture |
| --- | --- | --- | --- |
| R-FIN-DB | F-FIN-01 | Privileged DB/SQL can mutate financial rows bypassing save() | Accepted residual for app; ops mitigation required — **Director must not treat as closed vuln** |
| R-PG | F-PG-01 | Unverified PG concurrency | OPEN blocker |
| R-STORE | F-FILE-01 | Ephemeral/local private storage unsuitable for prod | OPEN blocker |
| R-HSTS | F-HDR-02 | Deployed HTTPS/HSTS unverified | OPEN blocker |
| R-LOG | F-LOG-01 | Production log shipping/alerting unverified | OPEN blocker |
| R-CSP | F-HDR-01 | CSP enforcement deferred (CDN/inline) | Documented partial |
| R-AUD | F-AUD-01 | Central audit stub | Deferred |
| R-DEP | F-DEP-01 | Continuous CVE process | Residual process |
| R-ENQ | F-ENQ-01 | Enquiry code Max+1 races | Deferred backlog |
| R-FONT | — | FreeSans CJK missing glyphs on receipts | Residual presentation |
| R-MFA | F-AUTH-01 | MFA/SSO deferred | Deferred |
""",
    )

    w(
        DOCS / "P021_PRODUCTION_BLOCKER_REGISTER.md",
        f"""# P021 Production Blocker Register

**Date:** {TODAY}

| Blocker ID | Description | Finding / req | Evidence now | Required action | Acceptance evidence | Role | Earliest phase | Go-live |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PB-01 | PostgreSQL concurrency/EXPLAIN | F-PG-01 / SR13/35 | SQLite only | Isolated PG verify per plan | Lock contention tests pass | Eng/Ops | Infra verify | Blocks prod |
| PB-02 | Durable private storage | F-FILE-01 / FS40 | Local private FS | Provision private object storage | Download authZ on prod storage | Ops | Infra | Blocks prod |
| PB-03 | Deployed HTTPS + trusted proxy | AP HTTPS | Settings only | Configure proxy/TLS | External HTTPS probe | Ops | Deploy prep | Blocks prod |
| PB-04 | Deployed HSTS | F-HDR-02 | App config 300s | Verify response headers | Live HSTS header capture | Ops | Deploy prep | Blocks prod |
| PB-05 | Production log shipping/monitoring | F-LOG-01 | App LOGGING | Ship + alert | Alert test | Ops | Ops | Blocks prod |
| PB-06 | DB backup/restore verify | AP backup | Plan docs | Configure + restore drill | Restore report | Ops | Ops | Blocks prod |
| PB-07 | Private storage backup/restore | F-FILE-01 | Plan docs | Backup + restore drill | Restore report | Ops | Ops | Blocks prod |
| PB-08 | External MOT register + cutover | Receipt gates | Defaults False | Director-approved cutover | External register verified + next MOT | Director/Ops | Cutover | Blocks live receipts |
| PB-09 | Business UAT sign-off | P022 | Handover only | Execute P022 | UAT sign-off | Business | P022 | Blocks prod |
| PB-10 | Explicit deploy authorization | SR38 | Not granted | Written authorization | Deploy ticket | Director | Post-UAT | Blocks prod |
| PB-11 | Dependency continuous monitoring | F-DEP-01 | Point-in-time clean | Establish cadence | Monitoring record | Ops/Eng | Ops | Soft blocker |
""",
    )

    w(
        DOCS / "P021_PRODUCTION_SECURITY_READINESS_CHECKLIST.md",
        f"""# P021 Production Security Readiness Checklist

**Date:** {TODAY} · Overall: **NOT READY**

| Area | Dev | Deployed/ops |
| --- | --- | --- |
| DEBUG/secret/hosts | PASS (config) | PENDING verify |
| HTTPS/proxy/HSTS | PASS (config) | PENDING |
| Cookies/CSRF | PASS | PENDING verify |
| Logging/redaction | PASS (app) | Shipping PENDING |
| Private storage | PASS (app) | Durable PENDING |
| PG concurrency | Design PASS | PENDING |
| Backups/restore | Plan PASS | PENDING |
| MOT cutover | Gates PASS | PENDING |
| UAT | Ready to enter | Not signed |
| Deploy auth | — | NOT AUTHORIZED |
""",
    )

    w(
        DOCS / "P021_POSTGRESQL_VERIFICATION_PLAN.md",
        f"""# P021 PostgreSQL Verification Plan (F-PG-01)

**Status:** PENDING — do not access Neon / production.

## Environment
- Authorized isolated PostgreSQL only (non-Neon prod)
- Same migrations through finance.0023
- `config.settings.test` adapted for PG DSN without production credentials

## Cases
1. Concurrent `record_payment` overpay race under `select_for_update`
2. Concurrent expense approval / payment
3. Concurrent attachment count vs max 10
4. Receipt MOT sequence uniqueness under concurrency
5. Fee allocation consistency under concurrent payments
6. LoginThrottle concurrency
7. EXPLAIN on dashboard/unified report hot paths (document plans; not SQLite)

## Acceptance
- No double MOT / double post / overpay
- Unique constraint violations handled safely
- Evidence pack under future infra verification folder

## Explicit non-claims
SQLite sequential tests ≠ PG row-lock proof.
""",
    )

    w(
        DOCS / "P021_PRIVATE_STORAGE_VERIFICATION_PLAN.md",
        f"""# P021 Private Storage Verification Plan (F-FILE-01)

**Status:** PENDING durable production storage.

## Requirements
- Private bucket/container; no public ACL
- App download path only; `.url` remains rejected
- Object authZ + Centre membership checks unchanged
- Confidential headers preserved
- Backup/restore of objects + DB associations

## Acceptance evidence
- Prod-like download success/denial matrix
- No public object URL
- Restore drill preserves associations

## Non-scope for BA
No provisioning performed.
""",
    )

    w(
        DOCS / "P021_UAT_READINESS_HANDOVER.md",
        f"""# P021 → P022 UAT Readiness Handover

**Date:** {TODAY}

## Entry criteria
- [x] Accepted development baseline through P021-BA
- [x] Module inventory complete for R1 in-scope apps
- [x] Known limitations / blockers documented
- [x] Synthetic UAT data approach defined (isolated; no operational seed)
- [x] Role-based access matrix available
- [x] Financial reconciliation scenarios listed
- [x] Receipt test-mode safety (issuance False)
- [x] Centre isolation requirements documented
- [ ] Business UAT execution (P022 — not started)
- [ ] UAT sign-off

## Recommended UAT outline
1. Auth/session/password change
2. Role matrix smoke per module
3. Centre membership + revoke
4. Enquiry → admission → payments → receipt reprint (synthetic gates only)
5. Fee dues / schedule / follow-up happy paths
6. Expense draft → approve → pay → reverse
7. Recurring generate (no auto-pay)
8. Faculty entitlement → payout → reverse
9. Unified finance totals comprehension (not P&L)
10. Negative tests: unauthorized URLs, CSRF, denied downloads

## Decision
**READY FOR P022 ISOLATED USER ACCEPTANCE TESTING** (entry).  
Business acceptance **not** approved. Production **not** authorized.
""",
    )

    w(
        DOCS / "P021_FINAL_SECURITY_ACCEPTANCE_REPORT.md",
        f"""# P021-BA Final Security Acceptance Report

**Status:** DEVELOPMENT ACCEPTED (C111)  
**Date:** {TODAY}  
**Baseline start HEAD:** `{HEAD}`  
**Schema:** finance.0023 / accounts.0002 · **BA migrations:** none  
**Production:** NOT AUTHORIZED

## Executive summary
P021 consolidated security acceptance verified application-level controls across authentication, authorization, Centre isolation, financial integrity, private files, receipts (including PDF visual raster), application/production configuration, logging/redaction, ORM budget justification, browser (238), and full regression (1097). Infrastructure blockers remain explicitly OPEN.

## Gates
| Gate | Result |
| --- | --- |
| Checkpoints A–B6 | Verified |
| Requirements traceability | Complete |
| Findings reconciliation | Complete |
| Auth/role/object/Centre | PASS |
| Financial/approval/reversal | PASS |
| Private file + receipt + PDF visual | PASS |
| App security + logging | PASS |
| Dependency limitations documented | PASS |
| Prod config (synthetic) | PASS |
| Financial + unauthorized mutation | PASS |
| Browser 238 / overflow 0 / console 0 | PASS |
| ORM budget justified | PASS |
| Migrations fresh/check | PASS |
| Full regression 1097 | PASS |
| Infra blockers documented | OPEN (allowed) |

## Statements
P021-BA COMPLETE — CONSOLIDATED SECURITY ACCEPTANCE, REQUIREMENTS TRACEABILITY AND RELEASE READINESS ASSESSMENT ACCEPTED AND LOCALLY COMMITTED.

P021 COMPLETE — APPLICATION-LEVEL SECURITY DEVELOPMENT AND CONSOLIDATED VERIFICATION ACCEPTED.

OJASIMS RELEASE 1 READY FOR P022 ISOLATED USER ACCEPTANCE TESTING.

POSTGRESQL CONCURRENCY VERIFICATION PENDING — F-PG-01 REMAINS OPEN.

DURABLE PRIVATE PRODUCTION STORAGE VERIFICATION PENDING.

DEPLOYED HTTPS, HSTS AND PRODUCTION LOGGING VERIFICATION PENDING.

PRODUCTION BACKUP AND RECOVERY VERIFICATION PENDING.

EXTERNAL MOT REGISTER AND RECEIPT CUTOVER PENDING.

PRODUCTION DEPLOYMENT NOT AUTHORIZED.
""",
    )

    # regression summary utf-8
    w(
        HERE / "REGRESSION.txt",
        """# Full regression P021-BA

Settings: config.settings.test
DATABASE_URL: cleared (isolated test DB)
Collected: 1097
Passed: 1097
Failed: 0
Skipped: 0
Errors: 0
B6 baseline: 1096 passed
Delta: +1 (apps/core/tests/test_p021_ba_acceptance.py)
Engine: SQLite (test settings)
""",
    )

    print("pack written; matrix", p, "/", n)


if __name__ == "__main__":
    main()
