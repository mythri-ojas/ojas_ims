# P019-BA — Database Verification

## Migration requirement

**None.** Schema remains `finance.0022_faculty_compensation_payout_foundation`.

| Check | Result |
| --- | --- |
| `makemigrations --check --dry-run` | No changes detected |
| No `0023_*` faculty dashboard migration | PASS |
| Fresh isolated migrate (browser runner) | PASS |
| Upgrade compatibility | PASS (additive chain 0019–0022 unchanged) |

## Constraints / indexes

No BA schema changes. Existing FCA/FCE/FCPAY sequences, Centre FKs, and payout status constraints preserved.

## PostgreSQL

| Item | Status |
| --- | --- |
| EXPLAIN on FC aggregations | **BLOCKED** — no authorized isolated PostgreSQL environment used |
| Concurrency / locking | **BLOCKED** — same |
| Neon | Not contacted |

SQLite acceptance does **not** prove PostgreSQL production performance.
