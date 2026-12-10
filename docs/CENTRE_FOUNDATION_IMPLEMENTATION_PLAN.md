# Centre Foundation Implementation Plan (P018-CF)

**Status:** Roadmap after P018-CF-A architecture. **No implementation started.**
**Parent:** `docs/CENTRE_FOUNDATION_SPECIFICATION.md`
**Expense dependency:** Must complete accepted Centre Foundation before **P018-B2**.

Recommendations in the decision register are **not approved**.

---

## 1. Phase overview

| Phase | Objective | Schema? | Stop until authorized |
| --- | --- | --- | --- |
| **P018-CF-A** | Architecture & business specification | No | Complete when docs accepted |
| **P018-CF-B1** | Centre Master schema + management UI | Yes | Explicit schema auth + D-CF subset |
| **P018-CF-B2** | User–Centre membership + assignment UI | Yes | After B1 |
| **P018-CF-B3** | Scope helpers, selection, fail-closed integration hooks | Limited | After B2 |
| **P018-CF-BA** | Consolidated Centre Foundation acceptance + Git checkpoint | No | After B3 |
| **P018-B2** | Expense creation + documents | Yes | After CF-BA + expense decisions |

**Phase boundary recommendation (D-CF-32):** Keep **three separate implementation phases** (B1/B2/B3) plus BA. Combining B1+B2 is acceptable only with explicit approval; do not silently merge B3 scope into B1.

---

## 2. Phase detail

### P018-CF-A — Architecture (this task)

- Repository-grounded assessment; D-CF register; ARC01–ARC50.
- Documentation only; no commit required by task (leave uncommitted unless later authorized).

### P018-CF-B1 — Centre Master

- **Objective:** Durable `Centre` CRUD lifecycle (soft deactivate).
- **Depends:** CF-A acceptance; D-CF-01…08, 25–26, 30 (minimum).
- **Schema:** Centre only (no Expense FK).
- **Out of scope:** Membership, expense, backfill, branding rewrite as security.

### P018-CF-B2 — Membership

- **Objective:** `UserCentreMembership`; assign/revoke; bootstrap assignments.
- **Depends:** B1; D-CF-10…21, 26.
- **Schema:** Membership (+ optional history if approved).
- **Out of scope:** Expense scoping; changing enquiry/admission access rules.

### P018-CF-B3 — Scope integration

- **Objective:** `common.permissions` centre helpers; selection UX; request-time enforcement utilities for future expense views.
- **Depends:** B2; D-CF-21…24, 09, 23.
- **Schema:** Prefer none; session preference only if approved.
- **Out of scope:** Implementing Expense model; scoping existing fee modules.

### P018-CF-BA — Acceptance

- Full matrix + E2E + regression + browser + migration upgrade from `finance.0014` baseline + ORM checks.
- Local Git checkpoint only when authorized.

### P018-B2 — Expense creation

- Blocked until CF-BA accepted and EX18 association path is real.
- Must use Centre PROTECT + snapshots; keep ExpenseCategory org-wide.

---

## 3. Acceptance gates (high level)

| Gate | Requirement |
| --- | --- |
| CF-A | Architecture docs + ARC50 + regression unchanged |
| CF-B1 | Approved schema only; additive migration; no seeds unless D-CF-25 approves; tests |
| CF-B2 | Membership uniqueness; assignment authz; no privilege escalation |
| CF-B3 | Fail-closed helpers; no localStorage authz; existing modules unaffected |
| CF-BA | Consolidated acceptance; production safety; no Neon |
| B2 | Explicit expense authorization after CF-BA |

---

## 4. Open business decision register (D-CF-01…32)

| ID | Question | Options | Recommended | Rationale | Security | Financial | Schema | Depends / phase |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-CF-01 | Application placement | core / new centres app / finance / accounts | **core** | Baseline institute settings; cross-module | Med | Low | New core migrations | CF-B1 |
| D-CF-02 | Centre name uniqueness | Org-wide CI / per something else | **Org-wide CI unique** | Single org app | Low | Low | UniqueConstraint Lower(name) | CF-B1 |
| D-CF-03 | Centre code format | Pattern / free text / none | **`^[A-Z0-9_-]{2,16}$` uppercased** | Parallel to category codes; short | Med | Low | CharField + unique | CF-B1 |
| D-CF-04 | Code mutability | Always editable / freeze after create / freeze after first financial ref | **Freeze after first financial reference** | Snapshot integrity | High | High | Service rule | CF-B1/B2+ |
| D-CF-05 | Mandatory Centre fields | id+code+name+active+actors vs +address block | **code, name, is_active, actors, timestamps required; address optional** | Minimal viable | Low | Low | Field nullability | CF-B1 |
| D-CF-06 | Address requirements | Required / optional / structured only | **Optional free-text address + optional city/state/PIN** | Avoid blocking bootstrap | Low | Low | blank fields | CF-B1 |
| D-CF-07 | Centre management roles | Dir / Dir+Admin / +Manager | **Director + Admin manage** | Matches sensitive masters | High | Med | Perm helpers | CF-B1 |
| D-CF-08 | Deactivation rules | Soft only; block new expenses & new memberships | **Soft deactivate; block new expenses & new memberships** | Preserve history | High | High | is_active | CF-B1 |
| D-CF-09 | Historical access to inactive centres | Deny all / allow read for entitled records | **Allow historical read for entitled users; deny new ops** | Reporting truth | High | High | Scope helpers | CF-B3 |
| D-CF-10 | Director org-wide access | Yes / membership only | **Yes — explicit org-wide** | R1 oversight | High | High | Helper flag | CF-B2/B3 |
| D-CF-11 | Admin org-wide vs assigned-only | Org-wide / membership only / hybrid | **Org-wide manage for R1** (revisit multi-centre growth) | Bootstrap + ops | High | High | Helper flag | CF-B2 |
| D-CF-12 | Manager centre access | Membership only / none | **Membership only** | Least privilege | High | Med | Membership | CF-B2 |
| D-CF-13 | Accountant centre access | Membership only | **Membership only** | Expense pay scope | High | High | Membership | CF-B2 |
| D-CF-14 | Counsellor centre access | None for expenses / membership for future | **No expense centre access in R1** | Matches EX expense roles | Med | Low | — | CF-B2 |
| D-CF-15 | Multiple centre memberships | Allow / single only | **Allow multiple** | Future multi-centre | Med | Med | Unique pair | CF-B2 |
| D-CF-16 | Membership assignment authority | Dir+Admin / +Manager | **Director + Admin** | Prevent escalation | High | Med | Perms | CF-B2 |
| D-CF-17 | Self-assignment | Allow manage roles / deny all self | **Deny self-assign for non-manage; manage roles may assign others including self for bootstrap** | Control | High | Low | Service rules | CF-B2 |
| D-CF-18 | Cross-centre assignment | Org-wide managers only / restricted | **Only org-wide centre managers** | Anti-escalation | High | Med | Checks | CF-B2 |
| D-CF-19 | Membership revocation | Soft inactive / hard delete | **Soft inactive; retain row** | Audit | High | Med | is_active | CF-B2 |
| D-CF-20 | Membership history table | Required / defer log-only | **Defer separate history table; use row + log-only** | Avoid premature schema | Med | Low | Optional later | CF-B2 |
| D-CF-21 | Default centre | Membership flag / session only / none | **Optional is_default on membership** | UX | Med | Low | Field | CF-B2/B3 |
| D-CF-22 | Centre switching | Session convenience + server check | **Session/UI convenience; server re-validates** | Prevent stale authz | High | Med | Session key | CF-B3 |
| D-CF-23 | All Centres option | Dir (+Admin) reports only / none | **Director (+Admin if org-wide) for reports** | Need vs leakage | High | High | UI + scope | CF-B3 |
| D-CF-24 | Users without membership | Fail-closed centre features; keep other modules | **Fail-closed centre-dependent only** | Compatibility | High | Med | Messages | CF-B3 |
| D-CF-25 | Initial centre creation | Empty / seed Anantapuramu / multi-seed | **Empty master; manual create** (optional approved single seed later) | No silent Bengaluru | Med | Low | Optional data mig | CF-B1 |
| D-CF-26 | Membership bootstrap | Org-wide managers create first links | **Org-wide Dir/Admin bootstrap without prior membership** | Avoid deadlock | High | Med | Exception rule | CF-B2 |
| D-CF-27 | Future expense centre mutability | Lock after submit / after approve / editable draft only | **Editable in DRAFT; lock after submit/approve** | Financial integrity | High | High | Expense rules | P018-B2 |
| D-CF-28 | Future expense centre snapshots | Name only / name+code | **name + code snapshots** | History | Med | High | Expense fields | P018-B2 |
| D-CF-29 | Existing record backfill | Never auto / optional project | **No automatic backfill** | Preserve C50/C51 | High | High | None in CF | forever unless approved |
| D-CF-30 | Navigation placement | Centres link / under Settings / under Expenses | **Dedicated Centres link for manage roles** (not under Expenses only) | Discoverability | Low | Low | Sidebar | CF-B1 |
| D-CF-31 | Org-wide reporting | Dir / Dir+Admin | **Director + Admin** | Align expense report sensitivity | High | High | Report scope | CF-B3/B6 |
| D-CF-32 | CF phase boundaries | Separate B1/B2/B3 / combine | **Separate B1, B2, B3 + BA** | Controllable acceptance | Low | Low | — | all |

---

## 5. P018-CF-B1 readiness recommendation

**Ready to start P018-CF-B1 only after:**

1. Explicit architecture acceptance of P018-CF-A docs.
2. Decisions on **D-CF-01, D-CF-02, D-CF-03, D-CF-05, D-CF-07, D-CF-08, D-CF-25, D-CF-30** (minimum).
3. Explicit user authorization to implement Centre Master schema/UI.
4. Confirmation that ExpenseCategory remains org-wide and no financial backfill is authorized.

**Do not** start CF-B2/B3, Centre seeds (unless D-CF-25), or P018-B2 from CF-A.
