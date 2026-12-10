# 09 — Production Safety

## Verified

| Control | Status |
| --- | --- |
| `RECEIPT_ISSUANCE_ENABLED` base False | PASS |
| `RECEIPT_EXTERNAL_REGISTER_VERIFIED` base False | PASS |
| `RECEIPT_VOID_INTEGRATION_READY` base True / test False | PASS (intentional) |
| `RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED` base False / test True | PASS (intentional) |
| No `.env` modification | PASS |
| No Neon access | PASS |
| No live MOT issuance | PASS |
| No operational Centre/membership seed outside isolated tests | PASS |
| No push / merge / deploy | PASS |
| No new migrations | PASS |
| Reporting remains read-only | PASS |
| No permission expansion | PASS |

## Not authorized by P020-BA

- Production deployment
- Live fee-schedule activation
- External MOT register cutover
- Durable private object storage cutover
- PostgreSQL concurrency sign-off
