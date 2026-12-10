# Expense Management Traceability Matrix (P018-BA / C67)

| Decision | Requirement | Implementation | Tests / Evidence | Status | Limitation |
| --- | --- | --- | --- | --- | --- |
| C49 / EX01–EX22 | Architecture requirements | Specs under `docs/EXPENSE_*` | `p018-a` | Accepted | Docs-only at A |
| C50–C51 | ExpenseCategory master | `finance.0014`, categories services | `p018-b1a` | Accepted | — |
| C52–C54 | Centre Foundation | `core.0001`/`0002` | `p018-cf-ba` | Accepted | Unscoped legacy modules unchanged |
| C55–C56 | Expense create/submit/attachments | `finance.0015` | `p018-b2a` | Accepted | Durable storage blocker |
| C57–C58 | Approval lifecycle | `finance.0016` | `p018-b3a` | Accepted | D-P018-13 amendments deferred |
| C59–C60 | Payments + reverse; C59 classifications | `finance.0017` | `p018-b4a` | Accepted | Advances deferred |
| C61–C62 / RE01–RE25 | Recurring templates | `finance.0018` | `p018-b5a` | Accepted | No scheduler |
| C63–C64 / ER01–ER30 | Reports + register | `expense_reports.py` | `p018-b6a` | Accepted | Historical as-of deferred (ER17) |
| C65–C66 / DE01–DE25 | Dashboard expense overview | `expense_dashboard.py` | `p018-b7a` | Accepted | No P020 |
| C67 | Consolidated BA | This pack | `p018-ba` | Accepted | Production not authorized |
| EX07 | Retrospective recognition | B4A/B6/BA financial scenarios | BA §25 | Accepted | No redesign |
| EX20 | Faculty excluded | Specs + no faculty expense models | Docs | Deferred to P019 | — |
| EX22 | Exports deferred | No export endpoints | Docs | Deferred | — |
