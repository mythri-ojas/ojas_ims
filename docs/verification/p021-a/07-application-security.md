# 07 — Application Security (CSRF/XSS/SQLi/Headers/Methods)

| Control | Result |
| --- | --- |
| CSRF middleware | Enabled |
| `csrf_exempt` | **None found** |
| `mark_safe` / `\|safe` | **None found** in app search |
| RawSQL / cursor.execute | **None found** in app search |
| GET financial mutations | Not observed on reports/dashboard (P020) |
| Production headers | SSL redirect, nosniff, referrer same-origin, XFO DENY, secure cookies |
| CSP | **Absent** (**F-HDR-01**); CDN Bootstrap/Icons |
| HSTS | **Absent** in `production.py` (**F-HDR-02**) |
| Project `LOGGING` | **Absent** (**F-LOG-01**) |
| Error handling | Production DEBUG False; local DEBUG True |

Counsellor 403 console noise was corrected in P020-B6 by gating navigation — authorization not weakened.
