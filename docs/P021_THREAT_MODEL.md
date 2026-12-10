# P021 Threat Model (STRIDE) — P021-A / C97

Methodology: **STRIDE** per asset and trust boundary.  
Scope: OjasIMS R1 application as implemented at P020-BA baseline.  
No production attack testing. Synthetic/isolated review only.

## 1. Assets

| Asset | Classification |
| --- | --- |
| Staff credentials / sessions | Restricted |
| Student PII (name, mobile) | Confidential |
| Enquiry / admission records | Confidential |
| Payments, receipts, fee schedules | Restricted |
| Expense / reimbursement / faculty payout data | Restricted |
| Private expense attachments | Restricted |
| Centre membership graph | Internal / Confidential |
| Production secrets (`SECRET_KEY`, `DATABASE_URL`) | Restricted |
| Financial sequences (MOT/PAY/EXP/…) | Internal integrity |

## 2. Actors

| Actor | Capability |
| --- | --- |
| Anonymous user | Login page, static assets |
| Authenticated staff (least privilege roles) | Role-bounded modules |
| Privileged staff (Director/Admin) | Approvals, reversals, Centre admin |
| Finance role | Collections, expenses, receipts print (per matrix) |
| Compromised account | Inherits victim permissions |
| Malicious insider | Abuse of granted role |
| Staff Django admin user (`is_staff`) | Broad model access |
| External CDN compromise | Client-side script integrity risk |
| Hosting operator / DB admin | Infrastructure trust |

## 3. STRIDE scenarios (selected)

| ID | Category | Scenario | Existing controls | Residual risk |
| --- | --- | --- | --- | --- |
| T-S1 | Spoofing | Credential stuffing on `/accounts/login/` | Django password hashers; validators | No rate limit / lockout (**F-AUTH-01**) |
| T-S2 | Spoofing | Session fixation / stolen cookie | Production `Secure` cookies; logout | Missing explicit session rotation audit (**F-SESS-01**) |
| T-T1 | Tampering | Direct POST to approve/reverse URLs | Role + CSRF + lifecycle services | Admin ORM bypass (**F-FIN-01**) |
| T-T2 | Tampering | Hidden field price / Centre id | Server forms + services | Continual IDOR review (**F-OBJ-01**) |
| T-R1 | Repudiation | Deny financial reversal | Reason fields + domain history | No centralized immutable audit log (`audit` stub) (**F-AUD-01**) |
| T-I1 | Info disclosure | Login-only dashboard shows student mobiles | Login required | Any authenticated role can open dashboard (**F-AUTHZ-01**) |
| T-I2 | Info disclosure | Restricted finance via combined metrics | P020 envelopes | Regression risk; keep B3 tests |
| T-I3 | Info disclosure | Media files if publicly routed | Private storage `base_url=None`; no media URL in `config/urls.py` | Ephemeral disk; durable private storage missing (**F-FILE-01**) |
| T-D1 | DoS | Oversized uploads | 5MB / 10 file caps | No app-level global request throttling |
| T-E1 | Elevation | `is_staff` without business role | Separate from role helpers | Admin can mutate models (**F-ADM-01**) |
| T-E2 | Elevation | Superuser mapped to Admin role | `get_user_role` | Broad business + admin power |

## 4. Financial workflow threats

Payment collect → receipt issue → reverse/VOID; expense draft → approve → pay → reverse; faculty entitlement → approve → payout → reverse.

Primary threats: unauthorized mutation, double-pay, sequence collision under concurrency, self-approval, stale approval, receipt re-issue, attachment exfiltration.

Controls: atomic services, `select_for_update`, unique sequences, issuance env gates, Centre scoping, Director-only reverse patterns.

**PostgreSQL concurrency remains unverified in production-like conditions (accepted limitation).**

## 5. Out of scope attacks

Production Neon probing, live MOT issuance, real malware upload, social engineering of staff, physical theft of devices.
