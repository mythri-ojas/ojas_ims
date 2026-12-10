# P022-B4 Scenario Execution Matrix

**Status:** TECHNICAL EXECUTION COMPLETE
**Human review:** PENDING HUMAN REVIEW
**Production:** NOT AUTHORIZED

UFIN catalogue scenarios are executed directly. Shared AUTH, operational DASH, CENTRE, and unchanged E2E rows reuse accepted prior evidence where recorded.

| Scenario ID | Requirement | Expected | Actual | Evidence | Status | Variance | Defect | Method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UAT-UFIN-001 | UA01 | valid collections 200000.00 | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-002 | UA02 | gross collections 200000.00 | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-003 | UA03 | reversal adjustments 0.00 before reverse | 0.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-004 | UA04 | net adjusted 200000.00 | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-005 | UA05 | cash 160000.00 and online 40000.00 | {'CASH': Decimal('160000.00'), 'UPI': Decimal('40000.00')} | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-006 | FI01 | receipts not added to collections | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-007 | UA06 | valid expense payments 70000.00 | 70000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-008 | UA07 | valid faculty payouts 40000.00 | 40000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-009 | EX20 | faculty excluded from ordinary expense | 70000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-010 | UA10 | outflows 110000.00; difference 90000.00 | 110000.00/90000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-011 | UB01 | receivables 75000.00 | 75000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-012 | UB02 | pending fee admission count available | 5 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-013 | UB03 | overdue 20000.00 | 20000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-014 | UB04 | due today 10000.00 | 10000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-015 | UB05 | upcoming 25000.00 | 25000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-016 | UB06 | unscheduled 15000.00; review 5000.00 | 15000.00/5000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-017 | UB07 | vendor 30000.00; reimbursement 5000.00 | 30000.00/5000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-018 | UB08 | faculty payable 20000.00; total 55000.00 | 20000.00/55000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-019 | UB09 | pending approval 8000.00 excluded from payables | 8000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-020 | UB10 | retro 7000.00 excluded; recurring estimate excluded | 7000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-021 | FI17 | centre-specific expense 70000.00 | 70000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-022 | UC01 | centre B expense isolated 1000.00 | 1000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-023 | FI17 | centre student collections unavailable | UNAVAILABLE | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-024 | FI17 | centre student receivables unavailable | UNAVAILABLE | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-025 | UA20 | incompatible difference unavailable | UNAVAILABLE | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-026 | SEC | finance A cannot see centre B payments | 70000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-027 | SEC | forged centre restricted | RESTRICTED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-028 | SEC | inactive centre excluded | [] | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-029 | SEC | no-membership restricted | RESTRICTED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-030 | SEC | revoked membership restricted | RESTRICTED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-031 | UR01 | student drill-down 200000.00 | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-032 | UR02 | expense drill-down equals authorized posted payments | 71000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-033 | UR03 | faculty drill-down 40000.00 | 40000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-034 | UR04 | report pages HTTP 200 | {'overview': 200, 'activity': 200, 'expense': 200, 'faculty': 200, 'outflows': 200, 'receivables': 200, 'payables': 200, 'centres': 200, 'reversals': 200, 'search': 200, 'page': 200} | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-035 | UR05 | search preserves collector population | 200000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-036 | UR06 | stable payment ordering | payment_date desc, id desc | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-037 | UR07 | dashboard renders unified finance | 200 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-038 | UR08 | terminology excludes profit and bank labels | labels preserved | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-039 | UR09 | anonymous reports denied | 302 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-040 | UR10 | centre identities remain distinct | 1/2 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-041 | UF-ENV | available zero displayed as zero | 0.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-042 | UF-ENV | restricted amount is None | None | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-043 | UF-ENV | unavailable amount is None | None | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-044 | UF-ENV | unavailable chart value not coerced to zero | UNAVAILABLE | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-045 | C83 | org-wide authorized scope | ORG_WIDE | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-046 | SEC | staff counsellor expense restricted | RESTRICTED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-047 | UF-DIFF-RP | UF-DIFF-RP deferred | DEFERRED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-048 | UF-DIFF-RP | deferred amount is None | None | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-049 | UF-DIFF-RP | unknown metric deferred without amount | DEFERRED | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-UFIN-050 | UF-DIFF-RP | deferred metric not presented as implemented | absent from activity cards | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-DASH-019 | UD* | unified dashboard visible with activity cards | 5 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-DASH-020 | UD* | unavailable student centre card not shown as zero | unavailable | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-E2E-015 | UF* | unified totals after scripted mutations | 90000.00 | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-DAY-09 | UAT-UFIN/DASH | unified finance totals are not profit | collection-outflow difference labelled separately | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-A | B4 integrated workflow | workflow A reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-B | B4 integrated workflow | workflow B reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-C | B4 integrated workflow | workflow C reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-D | B4 integrated workflow | workflow D reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-E | B4 integrated workflow | workflow E reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-F | B4 integrated workflow | workflow F reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-G | B4 integrated workflow | workflow G reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-H | B4 integrated workflow | workflow H reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-I | B4 integrated workflow | workflow I reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-J | B4 integrated workflow | workflow J reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-K | B4 integrated workflow | workflow K reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-L | B4 integrated workflow | workflow L reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-M | B4 integrated workflow | workflow M reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-N | B4 integrated workflow | workflow N reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-O | B4 integrated workflow | workflow O reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-P | B4 integrated workflow | workflow P reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-Q | B4 integrated workflow | workflow Q reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-R | B4 integrated workflow | workflow R reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-S | B4 integrated workflow | workflow S reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-B4-WF-T | B4 integrated workflow | workflow T reconciles | PASS | docs/verification/p022-b4/scenario-results.json | PASS | 0.00 | — | django_testcase_service |
| UAT-AUTH-001 | IO01 | valid login | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-002 | IO01 | invalid login rejected | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-003 | IO01 | unknown user rejected | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-004 | IO01 | inactive denied | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-010 | IO02 | dashboard 200 | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-015 | IO01 | logout | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-020 | IO02 | seven roles | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-AUTH-021 | IO29 | 403 enquiry create | Reused unchanged evidence (P022-B1 AUTH) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-001 | IO03/IO04 | KPI reconcile | Reused unchanged evidence (P022-B1 DASH operational) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-002 | IO04 | total_admissions | Reused unchanged evidence (P022-B1 DASH operational) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-003 | IO04 | ongoing_batches | Reused unchanged evidence (P022-B1 DASH operational) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-004 | IO04 | new_enquiries | Reused unchanged evidence (P022-B1 DASH operational) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-005 | IO04 | enquiry_follow_ups | Reused unchanged evidence (P022-B1 DASH operational) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b1/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-A | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AA | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AB | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AC | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AD | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AE | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AF | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AG | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AH | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AI | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AJ | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AK | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AL | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AM | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AN | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-AN-LIFECYCLE | EF01-EF50 lifecycle | Monthly expenditure lifecycle reconciled | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-B | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-C | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-D | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-E | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-F | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-G | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-H | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-I | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-J | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-K | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-L | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-M | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-N | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-O | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-P | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-Q | IO39 | covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-R | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-S | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-T | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-U | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-V | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-W | IO04 | +5 enq +3 adm +3 new +2 ongoing | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-X | EF01-EF50 | Integrated workflow covered by executed B3 services | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-Y | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-E2E-Z | SF E2E | overlay covered | Reused unchanged evidence (P022-B1/B2/B3 E2E) | D:/New Volume (E)/Bangalore Company Data/ojas_ims/docs/verification/p022-b3/scenario-results.json | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-011 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-012 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-013 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-014 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-015 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-016 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-017 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |
| UAT-DASH-018 | IO03/IO04; C18; DB01-DB12 | Unchanged operational dashboard section covered by accepted B1 matrix | Reused unchanged B1 matrix PASS evidence | docs/P022_B1_SCENARIO_EXECUTION_MATRIX.md | PASS | 0.00 | — | reused_prior_evidence |

## Deferred verification

- Seven-width browser coverage beyond 375/768/1440 is deferred under the revised risk-based policy. Representative financial screens were checked at those three widths.
- ORM populations of 500 and 1000 are deferred because query counts stayed bounded at populations near 10 and at 100, and no scaling defect was suspected.
- PostgreSQL performance verification is not claimed.
