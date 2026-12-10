# P021-B1 — Authentication, Password and Session Security

**Phase:** P021-B1 / P021-B1A  
**Decisions:** C99 (implementation), C100 (acceptance)  
**Schema:** additive `accounts.0002_login_throttle_foundation` (`LoginThrottle`)  
**Production:** NOT AUTHORIZED  

## Policy (accepted)

| Control | Value |
| --- | --- |
| Minimum password length | 15 (password-only auth) |
| Maximum password length | 256 (supports ≥64) |
| Common / numeric / similarity validators | Django built-ins preserved |
| Hashing | Django password hashers unchanged |
| Legacy short passwords | Remain valid for login (validators on set only) |
| Failed login threshold | 5 / username |
| Temporary restriction | 15 minutes (no permanent lockout) |
| Client abuse threshold | 20 failures / client key / window |
| Client IP source | `REMOTE_ADDR` by default; XFF only if explicitly trusted |
| Idle timeout | 30 minutes |
| Absolute session lifetime | 12 hours (`SESSION_COOKIE_AGE`) |
| Remember-me | Not offered in R1 |
| Logout | POST + CSRF (GET → 405) |
| Failure messages | Generic (no user/lock enumeration) |
| Admin login | Same throttle form (`OjasAdminAuthenticationForm`) |

## Architecture

1. **Password validators** — `AUTH_PASSWORD_VALIDATORS` in `config/settings/base.py` + `MaximumLengthValidator`.
2. **LoginThrottle** — DB rows keyed by `(scope, key)` with `select_for_update` for cross-worker safety.
3. **Forms** — `OjasAuthenticationForm` / `OjasAdminAuthenticationForm` enforce throttle before authenticate; clear username throttle on success; do not extend restriction while blocked.
4. **Session middleware** — idle/absolute enforcement; flush stale `_auth_user_id` when backend rejects inactive users (so reactivation cannot restore the session); activity stamp throttled to ≥60s to avoid per-request session writes.
5. **Signals** — `user_logged_in` stamps absolute/idle clocks after Django session rotation.
6. **Cookies** — HttpOnly + SameSite=Lax in base; Secure flags remain production-only.

## Deferred (not B1)

F-HDR-02, F-LOG-01, F-AUTHZ-02, F-FIN-02 and all P021-B2+ findings remain for their assigned phases.

## Migration notes

- Additive only: creates `accounts_loginthrottle`.
- No financial schema changes; no User redesign.
- Retention: throttle rows are operational state; cleared/reset on success or window expiry.
- Concurrency: `select_for_update` inside `transaction.atomic`.
