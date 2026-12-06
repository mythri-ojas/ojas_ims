# P021 Data Classification Register (P021-A)

Classifications: **Public** · **Internal** · **Confidential** · **Restricted**.

No Aadhaar/PAN/bank-account fields were confirmed in models during this audit. Do not assume they exist.

| Data element | Class | Storage | Access basis | Notes |
| --- | --- | --- | --- | --- |
| Marketing/static branding assets | Public | `static/` | Unauthenticated static | Official logo |
| Course catalogue fields | Internal | DB | Course view roles | Fees may be Confidential |
| Staff username | Internal | DB | Auth/admin | |
| Password hashes | Restricted | DB | System only | Never document values |
| Session identifiers | Restricted | Session store | Browser cookie | Secure in production |
| `SECRET_KEY` / `DATABASE_URL` | Restricted | Env (untracked) | Host | |
| Student name / mobile | Confidential | Enquiry/Admission | Module roles; **also dashboard for any login** | Leakage finding |
| Enquiry remarks / follow-ups | Confidential | DB | Enquiry roles | |
| Admission fee agreements | Restricted | DB | Admission/finance roles | |
| Payment amounts / modes / refs | Restricted | DB | Payment view/collect | |
| Receipt snapshots / MOT numbers | Restricted | DB + PDF | View vs print roles | Issuance gated |
| Fee schedules / installments / follow-ups | Restricted | DB | Fee dues matrices | |
| Expense amounts / vendors | Restricted | DB | Expense + Centre | |
| Employee reimbursement linkage | Restricted | DB | Expense funding class | |
| Faculty compensation / payouts | Restricted | DB | FC matrices | EX20 separation |
| Expense attachments | Restricted | `MEDIA_ROOT/private` | Scoped download | Durable storage blocker |
| Centre membership | Confidential | DB | Centre admin + authz | |
| Audit/history rows (domain) | Confidential | Domain tables | Role-bounded | Central audit stub |
| Application logs | Internal→Confidential | Host logs | Operators | Avoid PII/payment payloads |

## Retention / deletion

Financial history must be preserved (reversals, not hard-delete). Automated deletion is **out of scope**. Legal/privacy review remains an operational requirement — technical controls alone do not claim Indian DPDP compliance.
