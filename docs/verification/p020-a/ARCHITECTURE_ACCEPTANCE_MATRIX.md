# P020-A Architecture Acceptance Matrix (60 scenarios)

**Legend:** `AV` = Architecture verified against repository evidence · `FI` = Future implementation acceptance · `DF` = Deferred · `BK` = Blocked decision (none expected)

Parent baseline: P019-BA `757d76715eb2ac6856457e7c38f7fb4674d5ab15` · C81 · `finance.0022`

---

## ARC01–ARC10 — Architecture and source inventory

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| ARC01 | P019-BA HEAD is acceptance commit | AV | `git rev-parse HEAD` → `757d767…` |
| ARC02 | Parent baseline hash present in history | AV | `b4b29c8` is B6 parent |
| ARC03 | C81 accepted in DECISION_LOG | AV | DECISION_LOG C81 |
| ARC04 | finance.0022 is latest migration | AV | showmigrations / files |
| ARC05 | Payment model has no Centre FK | AV | `apps/finance/models.py` Payment |
| ARC06 | Expense/ExpensePayment/FC have Centre attribution | AV | models centre FK + snapshots |
| ARC07 | EX20 separation documented in readiness + P019 | AV | P020 readiness; FC specs |
| ARC08 | No P020 application code in this phase | AV | git diff scope docs-only |
| ARC09 | Readiness note exists and non-implementing | AV | `P020_FINANCE_INTEGRATION_READINESS.md` |
| ARC10 | Transaction services remain authoritative (FI23) | AV | Spec FI23; no replacement proposed |

## MET01–MET15 — Financial metric definitions

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| MET01 | Metric families A–G defined | AV | Metric dictionary |
| MET02 | UF-STU-VALID = POSTED Payment | AV | FI01 + dictionary |
| MET03 | Receipt not additional collection | AV | Spec § student rules |
| MET04 | UF-EXP-VALID = POSTED ExpensePayment | AV | FI02 + P018 dict |
| MET05 | UF-FC-VALID = POSTED FacultyCompensationPayout | AV | FI03 + P019 dict |
| MET06 | Approved ≠ settlement | AV | FI05 |
| MET07 | Pending ≠ obligation | AV | FI08 |
| MET08 | Recurring estimates excluded from OBL/PAY | AV | FI09 + P018 REC-EST |
| MET09 | Period activity ≠ current balances | AV | FI07 |
| MET10 | UF-OUT-VALID = EXP valid + FC valid | AV | Dictionary |
| MET11 | UF-DIFF-CO labelled not profit | AV | FI21–FI22 |
| MET12 | Gross uses payment_date | AV | Dictionary |
| MET13 | Reversal adj uses reversed_at IST | AV | FI06 |
| MET14 | Decimal + IST + FY Apr–Mar | AV | FI13–FI15 |
| MET15 | Unauthorized ≠ zero | AV | FI18 |

## FIN01–FIN10 — Reconciliation and separation

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| FIN01 | Synthetic base reconciliation totals | AV | Spec §10 expected ₹ |
| FIN02 | Synthetic reversal reconciliation totals | AV | Spec §10 reversal table |
| FIN03 | Cross-period reversal design | AV / FI | Spec §10; implement in B2 |
| FIN04 | EX20 no ExpensePayment as faculty payout | AV | Inventory + EX20 |
| FIN05 | No SUM DISTINCT money strategy | AV | Spec §11 |
| FIN06 | Retro recognition not second outflow | AV | FI10 |
| FIN07 | Employee reimb separate from vendor | AV | FI11 |
| FIN08 | UF-PAY-TOTAL composition | AV | Dictionary |
| FIN09 | UF-DIFF-RP deferred by preference | DF | Spec §9 / FI12 risk |
| FIN10 | Drill-down reconciles to population (FI19) | AV / FI | Contract; implement B6 |

## DAT01–DAT05 — Date bases and reversals

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| DAT01 | All metric date bases enumerated | AV | Spec §4 |
| DAT02 | Default period This Month | AV | Spec §4 |
| DAT03 | Week starts Monday (unless prior override) | AV | Spec §4 |
| DAT04 | Current balances labelled current not period-end | AV | FI07 |
| DAT05 | Historical as-of deferred | DF | FI12; ER17; FC flag |

## CTR01–CTR10 — Centre authorization and scope

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| CTR01 | Director org-wide policy | AV | permissions CENTRE_ORG_WIDE |
| CTR02 | Admin org-wide policy | AV | same |
| CTR03 | Manager membership scope | AV | Centre matrix |
| CTR04 | FINANCE membership scope | AV | Centre matrix |
| CTR05 | Counsellor no invented grants | AV | Security matrix |
| CTR06 | Active membership required | AV | Centre foundation |
| CTR07 | Revocation fail-closed | AV | Matrix §4 |
| CTR08 | All authorized Centres union for expense/FC | AV | Matrix |
| CTR09 | Legacy student Centre not inferred | AV | FI17 + Payment model |
| CTR10 | Combined totals unavailable when incomparable | AV | Matrix §3 |

## SEC01–SEC05 — Security

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| SEC01 | No new permission grants in P020-A | AV | Security matrix |
| SEC02 | Auth before aggregation | AV | FI16 |
| SEC03 | IDOR / filter widening forbidden | AV | Security matrix §4 |
| SEC04 | Read-only GET reporting | AV | FI20 |
| SEC05 | Production gates preserved | AV | FI24–FI25; settings policy |

## PLN01–PLN05 — Roadmap and production safety

| ID | Scenario | Result | Evidence |
| --- | --- | --- | --- |
| PLN01 | Phases A→B1…BA defined | AV | Implementation plan |
| PLN02 | B1 scope excludes UI/migrations | AV | Plan B1 |
| PLN03 | No Neon / .env / deploy in P020-A | AV | Spec production safety |
| PLN04 | Regression expected unchanged from P019-BA | AV / FI | pytest evidence |
| PLN05 | P020-B1 not started | AV | Scope boundary |

---

## Totals

| Category | Count | All AV/DF/FI as designed |
| --- | --- | --- |
| ARC | 10 | Yes |
| MET | 15 | Yes |
| FIN | 10 | Yes |
| DAT | 5 | Yes |
| CTR | 10 | Yes |
| SEC | 5 | Yes |
| PLN | 5 | Yes |
| **Total** | **60** | **Pass — no BK** |
