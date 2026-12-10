# 02 — Implementation summary

## Delivered

| Area | Implementation |
| --- | --- |
| Password policy | Min 15, max 256, common/numeric/similarity validators |
| Throttle | `LoginThrottle` + `login_throttle.py` (`select_for_update`) |
| App login | `OjasLoginView` + `OjasAuthenticationForm` |
| Admin login | `admin.site.login_form = OjasAdminAuthenticationForm` |
| Session | Idle 30m / absolute 12h; stale inactive flush; activity throttle 60s |
| Cookies | HttpOnly + SameSite=Lax in base; Secure in production |
| Logout | Existing POST+CSRF topbar; GET → 405 |
| Redirects | Django safe `next` handling; external rejected |

## Safety preserved

Receipt issuance gates, financial rules, permission matrices unchanged.  
Deferred findings F-HDR-02, F-LOG-01, F-AUTHZ-02, F-FIN-02 untouched.
