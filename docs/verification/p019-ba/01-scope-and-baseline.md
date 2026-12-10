# P019-BA — Scope and Baseline

## Approved definition

From `docs/FACULTY_COMPENSATION_IMPLEMENTATION_PLAN.md`:

> **P019-BA** | Consolidated acceptance | No schema | After B6

P019-BA is **not** a new feature phase. It consolidates verification of P019-A through P019-B6/B6A.

## Preflight (PASS)

| Check | Result |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `b4b29c8162c0c0418b7f98b99fb4b77f59fbd7d5` |
| Working tree | Clean at baseline |
| Ahead | 9 vs origin |
| B6/B6A evidence | Present under `docs/verification/p019-b6/` + `p019-b6a/` |
| Temp SQLite | Not tracked |

## Scope mapping

| ID | Description | Status before BA | BA work | Modules | Acceptance |
| --- | --- | --- | --- | --- | --- |
| BA-ARC | Architecture C68 / FC01–FC22 / D-P019-01…20 | Accepted A | Evidence re-verify | docs | Evidence pack + matrix ARC |
| BA-CFG | B1 agreements `finance.0019` | Accepted B1A | Re-verify | finance agreements | Matrix CFG + E2E |
| BA-ENT | B2 entitlement draft/submit | Accepted B2A | Re-verify | entitlements | Matrix ENT + E2E |
| BA-APR | B3 approve/reject/reopen/cancel | Accepted B3A | Re-verify | entitlements | Matrix APR + E2E |
| BA-PAY | B4 payouts/reversals `finance.0022` | Accepted B4A | Re-verify | payouts | Matrix PAY + FIN |
| BA-RPT | B5 register/reports | Accepted B5A | Re-verify | reports | Matrix RPT |
| BA-DSH | B6 dashboard strip | Accepted B6A | Re-verify | dashboard | Matrix DSH |
| BA-EX20 | Separation from Expense/Payment | Preserved | Cross-phase assert | finance | FIN/SEC |
| BA-SEC | Roles + Centre scope | Preserved | Matrix SEC | permissions/centres | SEC + E2E |
| BA-ORM | Bounded queries | Measured B4–B6 | Re-measure sample | helpers | ORM |
| BA-MIG | Schema freeze at 0022 | No BA migration | Fresh/upgrade check | migrations | MIG |
| BA-BRW | Cross-phase browser | Prior packs | New BA pack | UI | Browser evidence |
| BA-REG | Full suite regression | 927 baseline | Re-run | all | pytest |

## Out of scope (strict)

- P020 combined financial dashboard
- Payroll / taxation
- Exports
- Historical as-of reconstruction
- Optional payout proofs (D-P019-08) unless already delivered (deferred)
- Fee activation / live MOT / ISSUANCE / EXTERNAL
- Neon / production / push / merge / deploy
- Commit before explicit acceptance

## Dependencies

All B1–B6 accepted checkpoints; Centre Foundation; Expense EX20 separation; Faculty/Batch/Payment snapshot foundations.
