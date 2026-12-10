# Expense Management — Final Consolidated Acceptance (P018-BA)

**Result:** **P018-BA COMPLETE — P018 EXPENSE MANAGEMENT DEVELOPMENT ACCEPTED.**  
**Production deployment:** **NOT AUTHORIZED.**  
**Decision:** **C67**  
**Parent checkpoint:** `04edc32` (P018-B7A)  
**Evidence:** `docs/verification/p018-ba/`

---

## Scope

Consolidated verification of P018-A through P018-B7A. No new feature development. No P019/P020.

## Checkpoint chain (verified ancestors)

| Phase | Commit | Suite | Matrix | Browser |
| --- | --- | ---: | ---: | --- |
| A | `f2862bc` (bundled) | 690 | ARC 45 | — |
| B1A | `f2862bc` | 727 | 130 | 56/0 |
| CF-BA | `8d9b4ac` | 748 | E2E A–L | 7w/0 |
| B2A | `d335122` | 776 | 150 | 70/0 |
| B3A | `48f96a0` | 794 | 160 | 84/0 |
| B4A | `91ea0d5` | 814 | 200 | 112/0 |
| B5A | `30864c7` | 835 | 287 | 98/0 |
| B6A | `0039ae9` | 845 | 230 | 112/0 |
| B7A | `04edc32` | 857 | 220 | 112/0 |
| **BA** | *(this checkpoint)* | *see pack* | **≥300** | **196** |

Schema: Centre `core.0001`/`0002`; Expense through **`finance.0018`**. B6/B7/BA: no new finance migration.

## Mandatory financial scenario (§25)

Approved A–D ₹47,300; settlements ₹31,500; vendor ₹14,300; reimb ₹1,500; E estimate ₹0. After electricity reverse: valid ₹25,000; vendor ₹20,800; reimb ₹1,500; combined ₹22,300. Ungenerated recurring estimate excluded. EX07 retrospective D not double-counted.

## Production blockers (documented, not BA development blockers)

- Durable private object storage for attachments
- Isolated PostgreSQL concurrency / EXPLAIN
- Operational Centre/membership initialization
- Neon production migration
- Fee schedule activation / live MOT issuance
- B19/P021 immutability safeguards
- Historical as-of payable reporting
- CSV/Excel/PDF exports
- Push / merge / deploy

## STOP

Do not start P019 or P020. Do not push, merge, or deploy.
