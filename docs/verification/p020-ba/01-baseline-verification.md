# 01 — Baseline Verification

## Git

| Item | Value |
| --- | --- |
| Branch | `feature_1` |
| HEAD at BA start | `d3ee2be372b1e44c9d5094ef24736bb3e6f906c2` |
| Parent (B5/B5A) | `33ab82166f41a3b90576176a8b70803b2620db64` |
| Ahead (at start) | 5 (not pushed) |
| Working tree (at start) | Clean |

## Checkpoint chain

| Phase | Decision | Evidence |
| --- | --- | --- |
| P020-A | C82–C83 | `docs/verification/p020-a/` |
| P020-B1/B1A | C84–C85 | `p020-b1/` + `p020-b1a/` |
| P020-B2/B2A | C86–C87 | `p020-b2/` + `p020-b2a/` |
| P020-B3/B3A | C88–C89 | `p020-b3/` + `p020-b3a/` |
| P020-B4/B4A | C90–C91 | `p020-b4/` + `p020-b4a/` |
| P020-B5/B5A | C92–C93 | `p020-b5/` + `p020-b5a/` (matrix 200; browser 112) |
| P020-B6/B6A | C94–C95 | `p020-b6/` + `p020-b6a/` (matrix 220; browser 126; suite 1022) |
| P020-BA | **C96** | this pack |

## B6 retrieved evidence (not invented)

From `docs/verification/p020-b6a/REGRESSION.txt`:

- Matrix **220 PASS**; E2E A–Y PASS
- Browser **126**, overflows=0, console_errors=0
- Suite **1022 passed**
- Schema `finance.0022`
- Defects corrected: empty_fin mobile overflow; Counsellor 403 console noise (dashboard gate)
- `UNIFIED_DASHBOARD_QUERY_BUDGET=220`

## Production safety defaults (base)

| Setting | Base default | Test override |
| --- | --- | --- |
| `RECEIPT_ISSUANCE_ENABLED` | False | False |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` | False | False |
| `RECEIPT_VOID_INTEGRATION_READY` | **True** | **False** |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` | False | **True** |

## Migration freeze

Latest finance migration remains **`finance.0022`**. No BA migrations introduced.
