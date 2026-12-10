# 26 ORM verification

Status: PASS (with accepted dashboard assembler cost)

Engine: sqlite
Max queries: 342
Rows: [
  {
    "screen": "dashboard",
    "queries": 342,
    "path": "/"
  },
  {
    "screen": "admission_list",
    "queries": 7,
    "path": "/admissions/"
  },
  {
    "screen": "fee_dues_list",
    "queries": 21,
    "path": "/finance/fee-dues/"
  },
  {
    "screen": "fee_change_list",
    "queries": 4,
    "path": "/finance/fee-change-requests/"
  },
  {
    "screen": "admission_detail",
    "queries": 23,
    "path": "/admissions/4/"
  },
  {
    "screen": "collect_payment",
    "queries": 5,
    "path": "/finance/admissions/4/collect/"
  },
  {
    "screen": "receipt_detail",
    "queries": 3,
    "path": "/finance/receipts/1/"
  },
  {
    "screen": "schedule_detail",
    "queries": 16,
    "path": "/finance/admissions/4/fee-schedule/"
  },
  {
    "screen": "followup_detail",
    "queries": 13,
    "path": "/finance/fee-followups/1/"
  }
]
Not PostgreSQL performance evidence.
