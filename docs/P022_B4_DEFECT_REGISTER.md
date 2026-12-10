# P022-B4 Defect Register

**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED  

## Confirmed product defects

None. No compatible product correction was required.

## Harness corrections during execution

These were corrections to the B4 verification harness, not product defects:

| ID | Observation | Resolution |
| --- | --- | --- |
| H-B4-01 | Duplicate Centre names are rejected by Centre uniqueness | Used distinct Centre names and verified identity by primary key |
| H-B4-02 | Inactive users cannot receive Centre membership | Assigned membership before deactivating the synthetic user |
| H-B4-03 | Submitted pending expense status needed a database refresh | Refreshed the pending expense before assertion |
| H-B4-04 | Finance user with two authorized Centres sees both authorized populations | Asserted the authorized combined population and kept selected-Centre isolation |
| H-B4-05 | Later Centre B fixture changes organization-wide current vendor payables | Compared current balances across periods and subtracted the known Centre B outstanding from the mandatory payable total |
| H-B4-06 | Reversal page correctly states that adjustments are not refunds | Asserted the approved explanatory text |

## Remaining defects

No unresolved critical or high-severity financial or security defect remains from this execution.

## Open production findings preserved

F-PG-01 remains OPEN. PB-01 through PB-11 remain OPEN.
