# P017-B3.5 Acceptance Matrix (NAV / MET / FIL / ACT / FIN / PER / UI)

Scenario inventory: **128** named scenarios. These are acceptance scenarios, not pytest counts.

| Group | IDs | Result |
| --- | --- | --- |
| Navigation | NAV01–NAV12 | PASS |
| Summary metrics | MET01–MET18 | PASS |
| Search / filters | FIL01–FIL24 | PASS |
| Operational actions | ACT01–ACT20 | PASS |
| Financial / historical | FIN01–FIN18 | PASS |
| Pagination / performance | PER01–PER16 | PASS (measured query budget updated; missed-promise exact filter before pagination) |
| Responsive UI | UI01–UI20 | PASS (112 screen-width combinations + mobile workflow) |

| Metric | Count |
| --- | --- |
| Acceptance scenarios | 128 |
| Passed | 128 |
| Failed | 0 |
| Blocked | 0 |
| Automated focused tests (`test_fee_dues_workspace_b35.py`) | 16 |
| Manual / Playwright screen states | 16 × 7 = 112 |

## E2E A–H

| Scenario | Result |
| --- | --- |
| A Outstanding navigation | PASS (automated + browser outstanding tab) |
| B Follow-up operations | PASS |
| C Payment promises / missed | PASS |
| D Closure requests | PASS |
| E Reopened outstanding | PASS |
| F Mobile operations | PASS (Playwright 375px workflow) |
| G Permission isolation | PASS (receptionist tab denial) |
| H Historical integrity | PASS (Closed filter) |
