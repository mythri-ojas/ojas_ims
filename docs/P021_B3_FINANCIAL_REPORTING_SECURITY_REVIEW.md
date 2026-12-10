# P021-B3 — Financial Reporting Security Review

## Scope-before-aggregation

Unified finance services (`resolve_auth_context`, `evaluate_metric`, centre comparison, dashboard, reports) apply Centre authorization before aggregation. Unauthorized `uf_centre` / `centre` filters resolve to `CentreScopeMode.NONE` with no silent org-wide fallback.

## Isolation reconciliation (mandatory scenarios)

Synthetic Centres A/B produced:

| Scope | UF-OUT-VALID | UF-PAY-TOTAL |
| --- | --- | --- |
| Centre A | ₹1,77,500 → ₹1,65,000 after reversals | ₹62,500 → ₹75,000 |
| Centre B | ₹1,00,000 (unchanged) | ₹38,000 (unchanged) |
| Combined A+B | ₹2,77,500 → ₹2,65,000 | ₹1,00,500 → ₹1,13,000 |

Manager (A-only) cannot obtain B metrics or mutate B objects. Finance (A+B) sees combined authorized totals. No-membership → NONE. Counsellor with membership but without expense domain → RESTRICTED combined outflows.

## Legacy student (FI17)

Organization student collections ₹3,50,000 available org-wide when authorized. Centre-selected student metrics remain UNAVAILABLE (`LEGACY_STUDENT_CENTRE_UNSCOPED`). No fabricated Centre attribution.

## Drill-downs

Exact dashboard/report destinations preserve metric identity and selected Centre. Parameter tampering with unauthorized Centre ids fails closed.

## Read-only

Report/dashboard GET paths do not allocate financial identifiers or mutate workflows.
