# P022 UAT Master Plan

**Phase:** P022-A — UAT planning, environment, controls, and readiness pack  
**Date:** 8 December 2026  
**Baseline HEAD (P021-BA):** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Parent checkpoint:** `d6ae10dd46ec647a5b92ac1a2a63cbe6e3eaa375`  
**Branch:** `feature_1` (ahead of origin by 3 at planning start)  
**Schema freeze:** `finance.0023` / `accounts.0002`  
**P021-BA regression:** **1097 passed**  
**Business UAT execution:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Purpose

P022 is the isolated User Acceptance Testing programme for OjasIMS Release 1 after application-level security acceptance (P021-BA / C111). P022-A establishes the plan, controls, disposable environment, test-data contract, roles, defect process, reconciliation rules, and sign-off template. It does **not** authorize business scenario execution beyond environment smoke placeholders, and it does **not** authorize production, Neon access, live MOT issuance, or operational fee-schedule activation.

Entry evidence: `docs/P021_UAT_READINESS_HANDOVER.md`, `docs/P021_FINAL_SECURITY_ACCEPTANCE_REPORT.md`, `docs/verification/p021-ba/`.

---

## 2. Phase structure

| Phase | Scope | Business UAT status |
| --- | --- | --- |
| **P022-A** | Planning, isolated environment, synthetic fixtures, controls, packs | Planning / env smoke only — **NOT EXECUTED** for business scenarios |
| **P022-B1** | Operations: auth, dashboard, enquiry, course, faculty master, batch, **admission (authorized in B1)**, centre membership (partial) | B1/B1A technical pack (C113); human review pending |
| **P022-B2** | Student finance: remaining payment/receipt/dues/follow-up depth (ADM already exercised in B1) | NOT STARTED |
| **P022-B3** | Expense / recurring / faculty compensation | NOT STARTED |
| **P022-B4** | Unified finance reporting & drill-downs (in-scope metrics only) | NOT STARTED |
| **P022-B5** | Usability, responsive UX, negative security UAT | NOT STARTED |
| **P022-BA** | Consolidated business sign-off | NOT STARTED |

Sibling docs:

- [Scope & acceptance](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md)
- [Environment setup](P022_UAT_ENVIRONMENT_SETUP_GUIDE.md)
- [Test data](P022_UAT_TEST_DATA_SPECIFICATION.md)
- [Roles & responsibilities](P022_UAT_ROLE_AND_RESPONSIBILITY_MATRIX.md)
- [Defect process](P022_UAT_DEFECT_MANAGEMENT_PROCESS.md)
- [Sign-off template](P022_UAT_BUSINESS_SIGNOFF_TEMPLATE.md)
- [Execution roadmap](P022_UAT_EXECUTION_ROADMAP.md)
- [Financial reconciliation](P022_UAT_FINANCIAL_RECONCILIATION_SPECIFICATION.md)
- [Business requirements traceability](P022_BUSINESS_REQUIREMENTS_TRACEABILITY_MATRIX.md)
- [UAT scenario catalogue](P022_UAT_SCENARIO_CATALOGUE.md)
- Evidence pack: [`docs/verification/p022-a/`](verification/p022-a/README.md)

---

## 3. Decisions (P022-A planning package)

Formal `docs/DECISION_LOG.md` rows are **not** written by this documentation pack. The following IDs are reserved for P022-A adoption and later C112 acceptance:

| Decision | Content |
| --- | --- |
| **D-P022-01** | Accept **UA01–UA30** as the UAT controls package (isolation, synthetic data, gates, evidence, exclusions) |
| **D-P022-02** | Accept isolated environment architecture (`config.settings.uat`, `.uat/`, fail-closed `common.uat_safety`) |
| **D-P022-03** | Accept defect severity taxonomy and stop/continue rules |
| **D-P022-04** | Accept business sign-off policy and template usage |
| **C112** | Reserved for **P022-A acceptance** after evidence pack gates (later) |
| **D-P022-05** | Accept **IO01–IO40** institute operations UAT controls (P022-B1) |
| **C113** | Reserved for **P022-B1 / B1A acceptance** after operations UAT gates |

Production blockers **PB-01…PB-11** remain **OPEN** per `docs/P021_PRODUCTION_BLOCKER_REGISTER.md`. PB-09 (business UAT sign-off) is specifically owned by P022 execution phases, not by P022-A planning alone.

---

## 4. UA01–UA30 UAT controls package (D-P022-01)

These are **process / governance controls**, not new product features.

| ID | Control |
| --- | --- |
| UA01 | UAT runs only under `DJANGO_SETTINGS_MODULE=config.settings.uat` |
| UA02 | Environment marker `OJASIMS_ENVIRONMENT=OJASIMS_ISOLATED_UAT` and `UAT_ISOLATED=True` required |
| UA03 | Disposable SQLite only under `.uat/uat_db.sqlite3` (never project `db.sqlite3`, never Neon) |
| UA04 | Disposable media only under `.uat/media/` (never project `media/`) |
| UA05 | Seed/reset/cleanup refuse unless `common.uat_safety.assert_isolated_uat_environment` passes |
| UA06 | `RECEIPT_ISSUANCE_ENABLED=False` and `RECEIPT_EXTERNAL_REGISTER_VERIFIED=False` for all UAT runs |
| UA07 | Synthetic receipt path may use `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True` only; live MOT cutover remains blocked |
| UA08 | Credentials written only to `.uat/credentials.local.txt` (gitignored); never commit or paste secrets |
| UA09 | Synthetic fee amounts labeled non-operational (`SYNTHETIC UAT FEE — NOT OPERATIONAL PRICING`) |
| UA10 | No production `.env` mutation; no Neon / remote `DATABASE_URL` for UAT tooling |
| UA11 | Bind UAT runserver to localhost (`127.0.0.1`, default port 8830) |
| UA12 | Business scenarios use seeded synthetic users/centres only |
| UA13 | Scenario IDs use approved prefixes (`UAT-AUTH` … `UAT-E2E`) |
| UA14 | Every executed scenario records PASS / FAIL / BLOCKED / DEFERRED / NOT EXECUTED |
| UA15 | Deferred product topics are exclusions, not defects (see §6) |
| UA16 | Centre isolation exercised with multi-centre and revoked membership fixtures |
| UA17 | Role matrix coverage required before module sign-off |
| UA18 | Financial totals reconciled per [Financial Reconciliation Spec](P022_UAT_FINANCIAL_RECONCILIATION_SPECIFICATION.md) |
| UA19 | CSRF and unauthorized URL negative checks included in security/UX waves |
| UA20 | Private file downloads remain authorization-gated in UAT |
| UA21 | Defects logged under severity rules (D-P022-03) |
| UA22 | Critical/High financial or security defects block phase exit |
| UA23 | Evidence stored under `docs/verification/p022-*/` |
| UA24 | Automated regression (`config.settings.test`) remains separate from business UAT |
| UA25 | Browser verification viewports recorded when UI is exercised |
| UA26 | No schema change required for P022-A; freeze `finance.0023` / `accounts.0002` unless a later authorized defect fix requires additive migration |
| UA27 | Reset/cleanup require explicit `--yes`; database delete requires `--remove-database` |
| UA28 | Business sign-off uses the approved template (D-P022-04); unsigned = not accepted |
| UA29 | Production deploy, push, merge, MOT cutover, schedule activation remain out of UAT authority |
| UA30 | P022-BA consolidated sign-off cannot close while PB-01…PB-11 remain unaddressed for go-live (UAT may still complete isolated acceptance independently of infra PB items except PB-09) |

---

## 5. Planned scenario inventory (**565** — not 600)

Counts are planned for execution in B1–B5/BA. A round “**600**” figure is an **arithmetic error**; the authoritative module table below sums to **565**. Unique numbered catalogue IDs = **565**, including `UAT-E2E-001…015`. Letter-catalogue **E2E A–AD** and `UAT-DAY-*` are **overlays**, not additive to 565.

P022-A planning alone did not mark business scenarios PASS. P022-B1 technical execution covers the B1 candidate set AUTH25+DASH20+ENQ30+COURSE15+FAC20+BATCH25+**ADM30** = **165** (ADM executed in B1 under B1 authorization even though this table originally listed ADM under B2).

| Prefix | Module focus | Planned count | Target phase |
| --- | ---: | ---: | --- |
| UAT-AUTH | Login, session, password change, inactive/lockout behavior | 25 | B1 / B5 |
| UAT-DASH | Operations / unified dashboard tiles (in-scope KPIs) | 20 | B1 / B4 |
| UAT-ENQ | Enquiry create/list/follow-up/status | 30 | B1 |
| UAT-COURSE | Course master active/inactive | 15 | B1 |
| UAT-FAC | Faculty master (not compensation payouts) | 20 | B1 |
| UAT-BATCH | Batch lifecycle / capacity | 25 | B1 |
| UAT-ADM | Admission create / fee agreement / capacity | 30 | **B1** (authorized execution; was B2 in P022-A plan) / residual depth B2 |
| UAT-PAY | Payments, fee change gates, reverse (approved paths) | 40 | B2 |
| UAT-RCT | Synthetic receipt issue/void/reprint; MOT operational blocked | 25 | B2 |
| UAT-DUES | Fee dues, overdue, aging, schedule fail-closed | 55 | B2 |
| UAT-FUP | Fee follow-up, promises, closure/reopen workspace | 45 | B2 |
| UAT-EXP | Expense draft → approve → pay → reverse | 50 | B3 |
| UAT-REC | Recurring generate (no auto-pay) | 25 | B3 |
| UAT-FCOMP | Faculty entitlement / payout / reverse | 45 | B3 |
| UAT-UFIN | Unified finance activity/balance/report (excl. deferred metrics) | 50 | B4 |
| UAT-CENTRE | Centre membership, revoke, isolation | 30 | B1 / B5 |
| UAT-UX | Responsive layout, navigation, readability | 20 | B5 |
| UAT-E2E | Cross-module journeys (enquiry→admission→pay→dues) | 15 | B2–BA |
| **Total** | | **565** | |

Detailed mapping and acceptance rules: [Scope & Acceptance Criteria](P022_UAT_SCOPE_AND_ACCEPTANCE_CRITERIA.md). Sequencing: [Execution Roadmap](P022_UAT_EXECUTION_ROADMAP.md). B1 evidence: [`docs/verification/p022-b1/`](verification/p022-b1/README.md).

---

## 6. Explicitly deferred / out of UAT defect scope

Do **not** raise UAT defects for:

- MFA / SSO / Remember Me / self-service password reset (C17 / M6 / SR27)
- UF-DIFF-RP and other deferred unified-finance envelopes
- Exports (CSV/XLSX/PDF bulk) across expense/faculty/unified modules
- Payroll, tax, GL, bank reconciliation, P&L / “profit”
- Historical as-of balances where marked deferred
- Student Centre attribution backfill
- Live MOT issuance / external register cutover (PB-08)
- Operational fee-schedule ACTIVE activation (RC16 / OD22 fail-closed)
- SMS / WhatsApp / Celery messaging
- Refunds / unapproved partial-reverse paths
- Cash advances; approved expense amendments where deferred
- Certificates app; enquiry multi-course preferred timings (B2)
- GST tax invoice (B11)
- Durable production object storage (F-FILE-01 / PB-02) as a product gap
- Permission expansion / new roles beyond approved matrices

---

## 7. Environment & tooling (summary)

| Item | Value |
| --- | --- |
| Settings | `config.settings.uat` |
| Safety | `common/uat_safety.py` |
| Fixtures | `apps/core/uat_fixtures.py` |
| Commands | `seed_uat_synthetic`, `reset_uat_synthetic`, `cleanup_uat_artifacts` |
| Disposable root | `.uat/` → `uat_db.sqlite3`, `media/`, `credentials.local.txt` |
| Automated tests | `pytest` + `config.settings.test` (separate from business UAT) |

Full procedure: [Environment Setup Guide](P022_UAT_ENVIRONMENT_SETUP_GUIDE.md).

---

## 8. P022-A exit criteria (planning gate — not business sign-off)

| Gate | Status |
| --- | --- |
| Master plan + sibling specs published | This pack |
| UA01–UA30 / D-P022-01…04 documented | This pack |
| Isolated settings + safety + seed commands present in repo | Implemented under P022-A engineering |
| Environment smoke placeholders recorded | See verification pack `06` — results **PENDING / PLACEHOLDER** |
| Scenario inventory planned (**565**, not 600; overlays non-additive) | §5 |
| Business scenario execution | **NOT EXECUTED** |
| C112 formal acceptance | **PENDING** |
| Production authorization | **NOT AUTHORIZED** |

---

## 9. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**  
**NEON / OPERATIONAL DATABASE ACCESS NOT AUTHORIZED FOR UAT.**  
**LIVE MOT ISSUANCE NOT AUTHORIZED.**
