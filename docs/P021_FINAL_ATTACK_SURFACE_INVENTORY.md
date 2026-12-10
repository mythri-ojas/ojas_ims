# P021 Final Attack Surface Inventory

**Date:** 7 December 2026 · Reconciled beyond P021-A snapshot.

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
