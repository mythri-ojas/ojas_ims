# P020 Requirements Traceability Matrix (BA / C96)

Status legend: **I** implemented & verified · **D** deferred · **B** blocked · **N/A** not applicable.

| Req ID | Approved requirement | Component | Authoritative service | Test | Evidence | Result | Limitation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FI01 | Reuse authoritative finance services | `unified_financial_*` | domain services + `evaluate_metric` | BA/B1–B6 | p020-ba/03 | I | — |
| FI02 | No template monetary arithmetic | templates presentation-only | envelope `.amount` | BA SEC/UI | p020-ba/05 | I | — |
| FI03 | Decimal monetary arithmetic | services | `quantize_money` / Decimal | BA FIN | p020-ba/03 | I | — |
| FI04 | Scope before aggregation | centres / reporting | centre filter helpers | BA CTR | p020-ba/04 | I | — |
| FI05 | Independent domain permissions | auth context | `resolve_auth_context` | BA SEC | p020-ba/04 | I | — |
| FI06 | Compatible populations for combined metrics | OUT / DIFF-CO | activity + reporting | BA FIN | p020-ba/03 | I | unavailable when incompatible |
| FI07 | No restricted disclosure | envelopes | RESTRICTED | BA SEC | p020-ba/04 | I | — |
| FI08 | Unavailable ≠ zero | MetricAvailability | evaluate_metric | BA BND | p020-ba/04 | I | — |
| FI09 | Activity vs current balance dates | date contexts | activity vs as_of | BA BAL/REV | p020-ba/03 | I | — |
| FI10 | Gross / valid / reversal distinct | activity metrics | UF-*-GROSS/VALID/REV/NET | BA FIN/REV | p020-ba/03 | I | — |
| FI11 / EX20 | Faculty compensation separation | FC domain | faculty payout services | BA E2E-M | p020-ba/03 | I | — |
| FI12 | Pending ≠ approved obligations | UF-*-PEND | balances | BA FIN | p020-ba/03 | I | — |
| FI13 | Recurring estimates ≠ payments | recurring helpers | balances | B3/BA | p020-ba/03 | I | — |
| FI14 | Retrospective recognition rules | UF-EXP-RETRO | P018 services | BA E2E-H | p020-ba/03 | I | — |
| FI15 | Employee reimbursements identifiable | UF-EXP-REIMB | expense balances | BA E2E-G | p020-ba/03 | I | — |
| FI17 | No inferred student Centre | Centre-sliced student | UNAVAILABLE | BA CTR | p020-ba/04 | I | attribution absent |
| FI18 | Historical as-of deferred | balances | — | BA BAL | specs | D | deferred |
| UD* | Executive dashboard + FAC | `unified_financial_dashboard.py` | B1–B4 envelopes | B5A/BA DAS | p020-b5a + ba/05 | I | — |
| UR01–UR30 | Finance Reports + drill-downs | `unified_financial_reports.py` | B1–B5 | B6A/BA RPT/NAV | p020-b6a + ba/05 | I | no exports |
| UF-DIFF-RP | Receivables−payables difference | registry | deferred envelope | BA MET | dictionary | D | deferred |
| ARC | Architecture docs | specs | — | BA ARC | p020-a | I | — |
| ORM | Bounded queries | TruncMonth + gating | CaptureQueries | BA ORM | ba/06 | I | PG pending |
| SEC | No permission expansion | matrices | helpers | BA SEC | ba/04 | I | — |
| SAFE | No production activation | settings | base defaults | BA REG | ba/09 | I | — |
| MIG | No new migrations | finance.0022 | makemigrations check | BA REG | ba/08 | I | — |
| BRW | Browser verification | Playwright pack | — | BA browser | ba/07 | I | — |
| A11Y | Accessibility development checks | templates/shell | — | BA UI | ba/07 | I | not certified |
| EXP | CSV/XLSX/PDF exports | — | — | — | specs | D | deferred |
| GL | General ledger / bank / P&L | — | — | — | specs | D | deferred |

## Metric catalogue

All registered UF-* metrics in `METRIC_REGISTRY` (`unified_financial_reporting.py`) verified for identifier, calculation path, availability, and deferred markers. Deferred metrics must not appear as completed amounts.
