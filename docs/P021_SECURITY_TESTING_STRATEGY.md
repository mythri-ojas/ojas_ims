# P021 Security Testing Strategy (future phases)

Maps tests to SR* and findings. **Do not pad.** P021-A executes baseline regression only; does not add permanently failing security tests to the suite.

## 1. Test classes

| Class | Examples | Maps to |
| --- | --- | --- |
| Unauthenticated access | 302/403 on protected routes | SR01 |
| Unauthorized role | Counsellor expense approve POST | SR02–SR05, F-AUTHZ |
| Unauthorized object | Cross-user expense/payment pk | SR07, F-OBJ-01 |
| Unauthorized Centre | Scoped queryset deny | SR08–SR09 |
| Revoked membership | Prior URL fail-closed | SR09 |
| Tampered identifiers | Hidden centre/admission ids | SR07, SR20 |
| Self-approval | Creator approves own expense/FC | SR14 |
| Duplicate / stale approval | Double POST | SR12–SR14 |
| Concurrent finance | Parallel pay/reverse (PostgreSQL) | SR13, SR35, F-PG-01 |
| Overpayment | Collect beyond outstanding | SR11 |
| Unauthorized reverse | Non-Director reverse | SR15 |
| Receipt access | View vs print/PDF | SR17, SR22 |
| Private file access | Download without scope | SR22–SR23 |
| Invalid upload | exe/html/oversize | SR23 |
| CSRF | POST without token | SR19 |
| Unsafe GET | GET must not mutate finance | SR18, SR30 |
| SQLi / XSS probes | Harmless synthetic strings | SR20–SR21 |
| Leakage | Restricted amounts in HTML/JSON | SR10, SR32 |
| Session | Secure flags; logout | SR27 |
| Config | DEBUG/issuance defaults | SR26, SR38 |
| Regression | Full pytest | SR33 |

## 2. Isolation rules

- `config.settings.test` only; clear `DATABASE_URL`.  
- Synthetic fixtures; no production data.  
- No live MOT issuance; synthetic receipt flags test-only.  
- Do not commit secrets or personal data in evidence.

## 3. Acceptance mapping (BA later)

Every open High/Critical finding requires a verifying test or explicit accepted-risk decision before P021-BA.

**P021-BA (C111):** consolidated harness `apps/core/tests/test_p021_ba_acceptance.py`; evidence `docs/verification/p021-ba/`. High findings either remediated, partially remediated with residual documented, or OPEN as infrastructure blockers (F-PG-01, F-FILE-01 prod).
