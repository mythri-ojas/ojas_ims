# P021 Security Architecture Specification (P021-A / C97–C98)

**Phase:** P021-A — audit and architecture only.  
**Baseline:** P020-BA `b02aad4c34dfdbabd1f5dc1ac0863866e25a7d30` (C96).  
**Schema freeze:** `finance.0022` (no security migrations in P021-A).  
**Production deployment:** NOT AUTHORIZED.

## 1. Purpose

Define the security control architecture for OjasIMS R1, reconcile proposed security requirements with accepted business decisions, and bound remediation work for P021-B1…BA.

## 2. Review standards (non-certification)

| Standard | Version / reference used | Claim |
| --- | --- | --- |
| OWASP Top 10 | 2021 categories mapped to findings | Guidance only |
| OWASP ASVS | Level 2 **aligned** review intent | **Not** certified / not full compliance claim |
| OWASP Cheat Sheet Series | AuthN, Session, CSRF, XSS, File Upload | Guidance |
| CWE | Used for finding classification tags | Guidance |
| Django security docs | Django **5.2.17** | Verified stack |
| PostgreSQL integrity | Transaction / locking principles | Pending concurrency verification |

## 3. Security requirement catalogue (SR01–SR40)

Adopted under **C97** where compatible with accepted architecture:

| ID | Requirement | Status vs codebase |
| --- | --- | --- |
| SR01 | Auth mandatory for protected resources | Mostly met; Django auth URLs + `@login_required` on business views |
| SR02 | Server-side authorization | Largely met via `common.permissions` + domain helpers; **dashboard login-only gap** |
| SR03 | Deny by default | Intentional for domain helpers; dashboard/finance sections gate content but page is login-only |
| SR04 | Least privilege | Role matrices exist; `is_staff`/admin separate from business roles |
| SR05 | Role labels ≠ permissions | Helpers check role sets; do not trust template visibility |
| SR06 | `is_staff` ≠ business permission | Confirmed intent; admin still powerful when `is_staff` |
| SR07 | Object-level authorization | Domain-dependent; IDOR risks remain for review in B2 |
| SR08 | Centre scope before retrieval/aggregation | Met for Centre-scoped finance/expense/FC; student Centre attribution unavailable (FI17) |
| SR09 | Membership revocation effective next request | Verified in P020 tests |
| SR10 | No restricted data leakage | P020 reporting envelopes; residual dashboard PII exposure |
| SR11 | Financial mutations via authoritative services | Design intent; admin/ORM bypass paths documented |
| SR12 | Financial atomicity | `@transaction.atomic` + `select_for_update` in services |
| SR13 | Identifier uniqueness / concurrency | Sequence + unique constraints; PG concurrency pending |
| SR14 | Self-approval restrictions | Expense/FC matrices |
| SR15 | Reversal auth + reasons | Director (and domain rules) |
| SR16 | Financial history preserved | Reversal lifecycle; no hard-delete of payments |
| SR17 | Receipt immutability except VOID | P016 gates |
| SR18 | GET non-mutating for finance | P020 reports/dashboard; preserve UI prefs only |
| SR19 | CSRF on unsafe methods | `CsrfViewMiddleware`; no `csrf_exempt` found |
| SR20 | Safe rendering | Django autoescape; no `mark_safe`/`|safe` hits in app templates/code search |
| SR21 | SQL injection resistance | ORM-dominant; no app `RawSQL`/`cursor.execute` hits found |
| SR22 | Private files authorized each access | Download via scoped expense lookup; durable storage blocker |
| SR23 | Upload type/size limits | Settings limits PDF/JPEG/PNG/WebP ≤5MB ×10 |
| SR24 | Sensitive logging minimization | Guideline; not fully enforced/audited |
| SR25 | Secrets outside VCS | `.gitignore` + `.env.example`; `SECRET_KEY` from env |
| SR26 | Production fails safe | `DEBUG` default False; production SSL cookies; empty ALLOWED_HOSTS by default |
| SR27 | Session/auth policy | **Met in P021-B1** — base HttpOnly/SameSite/AGE; idle/absolute middleware; production Secure cookies |
| SR28 | Dependency review | Inventory + attempted audit; see findings |
| SR29 | Safe error handling | Production DEBUG False; local DEBUG True |
| SR30 | Reporting read-only | P020 |
| SR31 | Reporting scope compatibility | P020 FI17 / domain OR |
| SR32 | Zero ≠ restricted/unavailable | P020 envelopes |
| SR33 | Remediation preserves business rules | Gate for B* |
| SR34 | Isolated synthetic security tests | Strategy for B* |
| SR35 | PG concurrency documented | Pending Neon/PG verification |
| SR36 | No frontend-only auth | Emphasized; dashboard gap remains |
| SR37 | Traceable audit evidence | Domain history partial; `audit` app stub |
| SR38 | Production activation unauthorized | Preserved |
| SR39 | Deferred features stay deferred | Preserved |
| SR40 | Security acceptance ≠ deploy auth | Preserved |

## 4. Trust boundaries

1. Browser ↔ HTTPS reverse proxy (Render) ↔ Gunicorn/Django.  
2. Django ORM ↔ PostgreSQL (Neon in production target).  
3. Private filesystem storage (`MEDIA_ROOT/private`) ↔ authorized download views.  
4. Django admin (`is_staff`) ↔ same database (elevated trust).  
5. External CDN (jsDelivr Bootstrap/Icons) ↔ browser (supply chain).

## 5. Control layers

| Layer | Controls |
| --- | --- |
| Network/host | Render TLS; `SECURE_SSL_REDIRECT`; proxy SSL header |
| Application | Login, CSRF, role helpers, Centre membership, financial services |
| Data | Unique constraints, Decimal fields, PROTECT FKs, sequence tables |
| Presentation | Template autoescape; sidebar visibility (non-authoritative) |
| Operations | Env secrets; receipt issuance gates; test isolation |

## 6. Explicit non-goals for P021-A

No remediation implementation, MFA, IdP, new permissions, migrations, audit tables, triggers, Neon access, deploy, or deferred finance features.
