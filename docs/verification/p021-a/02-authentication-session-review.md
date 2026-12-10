# 02 — Authentication & Session Review

## Authentication

- Custom `accounts.User` (`AbstractUser`) with `Role` TextChoices.
- `django.contrib.auth.urls` for login/logout/password change/reset.
- Password validators: Django four defaults; test settings use fast hasher.
- Password hashes never exported in this audit.
- No MFA; no login rate limit (**F-AUTH-01**).
- Superuser mapped to ADMIN via `get_user_role`.

## Session / cookies

| Setting | Base | Production | Test |
| --- | --- | --- | --- |
| DEBUG | env default False | False | True (local) / test module |
| SESSION_COOKIE_SECURE | Django default | True | default |
| CSRF_COOKIE_SECURE | Django default | True | default |
| SESSION_COOKIE_HTTPONLY / SAMESITE | Django defaults (not overridden) | same | same |

Explicit session rotation policy on login not verified in custom code (**F-SESS-01**).
