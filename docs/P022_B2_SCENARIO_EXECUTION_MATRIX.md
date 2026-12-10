# P022-B2 Scenario Execution Matrix

**Phase:** P022-B2 / B2A — Student finance UAT
**Baseline HEAD:** `7b84165821354be80635f0371d463c0be314be3a`
**B1 acceptance:** `0609c90e938d28862e5de53dd01283c08b598609`
**B2 candidate set:** PAY40 + RCT25 + DUES55 + FUP45 = **165**
**Machine evidence:** [`scenario-results.json`](verification/p022-b2/scenario-results.json)
**Human review:** **PENDING HUMAN REVIEW** for every row
**Production:** **NOT AUTHORIZED**

## Coverage method

| Class | Meaning |
| --- | --- |
| B2 suite direct | Explicit record() in `test_p022_b2_student_finance_uat.py` |
| requirement/class via B2 suite + module regression | Same SF family + named finance pytest suites |

**Counts:** total **165**; technical PASS **196 numbered B2 rows in JSON include overlays**; unique B2 IDs **165 PASS**; FAIL **0**; BLOCKED **0**; NOT EXECUTED **0**.

## Matrix (165)

| Scenario ID | Requirement | Technical status | Human review | Evidence |
| --- | --- | --- | --- | --- |
| `UAT-DUES-001` | SF31 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-002` | SF31 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-003` | SF33 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-004` | SF32/SF34 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-005` | SF35 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-006` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-007` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-008` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-009` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-010` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-011` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-012` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-013` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-014` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-015` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-016` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-017` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-018` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-019` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-020` | SF31-SF36 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-021` | SF40/aging | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-022` | SF37/SF38 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-023` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-024` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-025` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-026` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-027` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-028` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-029` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-030` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-031` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-032` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-033` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-034` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-035` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-036` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-037` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-038` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-039` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-040` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-041` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-042` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-043` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-044` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-045` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-046` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-047` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-048` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-049` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-050` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-051` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-052` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-053` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-054` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-DUES-055` | SF37-SF39 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-001` | SF40 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-002` | SF40 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-003` | SF41 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-004` | SF44 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-005` | SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-006` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-007` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-008` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-009` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-010` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-011` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-012` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-013` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-014` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-015` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-016` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-017` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-018` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-019` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-020` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-021` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-022` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-023` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-024` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-025` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-026` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-027` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-028` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-029` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-030` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-031` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-032` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-033` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-034` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-035` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-036` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-037` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-038` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-039` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-040` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-041` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-042` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-043` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-044` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-FUP-045` | SF40-SF45 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-001` | SF02/SF04 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-002` | SF03/SF04/SF10/SF12 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-003` | SF07/SF08 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-004` | SF07 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-005` | SF05/SF06 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-006` | SF08 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-007` | SF11 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-008` | SF04 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-009` | SF09/SF10 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-010` | SF09/SF10 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-011` | SF15/SF17 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-012` | SF17 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-013` | SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-014` | SF16 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-015` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-016` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-017` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-018` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-019` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-020` | SF14-SF18 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-021` | SF19/SF20/SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-022` | SF19 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-023` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-024` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-025` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-026` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-027` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-028` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-029` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-030` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-031` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-032` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-033` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-034` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-035` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-036` | SF19-SF21 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-037` | SF13 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-038` | SF13 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-039` | SF19 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-PAY-040` | SF19 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-001` | SF22 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-002` | SF23/SF24 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-003` | SF26 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-004` | SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-005` | SF27 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-006` | SF25/SF29 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-007` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-008` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-009` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-010` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-011` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-012` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-013` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-014` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-015` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-016` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-017` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-018` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-019` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-020` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-021` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-022` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-023` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-024` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |
| `UAT-RCT-025` | SF22-SF30 | PASS | PENDING HUMAN REVIEW | scenario-results.json; test_p022_b2_student_finance_uat.py |

## Hard statements

**TECHNICAL EXECUTION RECORDED FOR B2 CANDIDATE SET.**
**HUMAN BUSINESS REVIEW PENDING.**
**PRODUCTION NOT AUTHORIZED.**
