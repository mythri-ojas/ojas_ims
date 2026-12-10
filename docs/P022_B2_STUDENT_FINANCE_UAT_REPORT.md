# P022-B2 Student Finance UAT Report

**Phase:** P022-B2 / B2A — Student finance technical UAT  
**Date:** 8 December 2026  
**Status (technical / C114):** ACCEPTED (see final acceptance report)  
**Baseline HEAD:** `7b84165821354be80635f0371d463c0be314be3a`  
**B1 acceptance:** `0609c90e938d28862e5de53dd01283c08b598609`  
**Schema freeze:** `finance.0023` / `accounts.0002`  
**Pre-B2 regression baseline:** **1110** passed  
**B2 harness:** `apps/core/tests/test_p022_b2_student_finance_uat.py`  
**Human business review:** **PENDING HUMAN REVIEW**  
**Production:** **NOT AUTHORIZED**  
**PB-01…PB-11:** remain **OPEN**

---

## 1. Purpose

Execute isolated student-finance UAT for payments, fee changes, reversals, synthetic receipts, fee schedules/FIFO, dues classification, and fee follow-ups — without activating operational MOT or fee schedules.

## 2. Decisions

| ID | Content |
| --- | --- |
| **D-P022-06** | Accept **SF01–SF50** as student finance UAT controls (definitions below; do not replace approved P015–P017 business rules) |
| **C114** | P022-B2 / B2A technical acceptance |

## 3. Scenario inventory

| Set | Count |
| --- | ---: |
| PAY | 40 |
| RCT | 25 |
| DUES | 55 |
| FUP | 45 |
| **B2 total** | **165** |

Catalogue remains **565**. Letter E2E overlays are non-additive.

## 4. SF01–SF50 student finance controls (D-P022-06)

| ID | Control |
| --- | --- |
| SF01 | Isolated synthetic financial UAT data |
| SF02 | Admission–payment integration preserved |
| SF03 | Decimal payment amounts |
| SF04 | Valid payments reconcile to balances |
| SF05 | Overpayments rejected |
| SF06 | Invalid amounts rejected |
| SF07 | Approved payment modes |
| SF08 | Non-cash references enforced |
| SF09 | Asia/Kolkata payment date rules |
| SF10 | Unique PAY-YYYY-#### identifiers |
| SF11 | Duplicate/idempotent payment protection |
| SF12 | Payment-time batch snapshots |
| SF13 | Unauthorized collections rejected |
| SF14 | Direct post-payment fee edits blocked |
| SF15 | Fee-change request lifecycle |
| SF16 | Self-approval prohibited |
| SF17 | Fee cannot fall below valid paid |
| SF18 | Rejection preserves balances |
| SF19 | Authorized atomic reversal |
| SF20 | Reversal history immutable |
| SF21 | Reversal ≠ refund |
| SF22 | Operational MOT issuance disabled |
| SF23 | Synthetic receipt issuance via approved override only |
| SF24 | Receipt numbers unique/immutable |
| SF25 | Reprint allocates no new number |
| SF26 | Receipt snapshots immutable |
| SF27 | Reversal auto-VOIDs eligible receipts |
| SF28 | No retrospective receipts for legacy payments |
| SF29 | Confidential receipt delivery controls |
| SF30 | A5 PDF design preserved |
| SF31 | Fee schedule lifecycle (DRAFT/ACTIVE/SUPERSEDED; public activate fail-closed) |
| SF32 | Installment totals / partial scheduling |
| SF33 | Deterministic FIFO allocation |
| SF34 | No retrospective baseline allocation |
| SF35 | Schedule review triggers |
| SF36 | Historical schedule versions preserved |
| SF37 | Overdue/dues date rules (Asia/Kolkata) |
| SF38 | Outstanding categories reconcile |
| SF39 | Review-required separate from confirmed overdue |
| SF40 | Follow-up ownership / one OPEN |
| SF41 | Payment promise lifecycle |
| SF42 | Promise fulfillment from eligible history |
| SF43 | Closure approvals authorized |
| SF44 | Settlement auto-closes eligible follow-ups |
| SF45 | Reopened reviews preserve closure history |
| SF46 | Finance dashboard drill-downs (student finance subset) |
| SF47 | Unauthorized actions cause no mutation |
| SF48 | Integrity anomalies fail safely |
| SF49 | Centre attribution limitations preserved |
| SF50 | Human business sign-off remains pending |

## 5. Execution summary

| Gate | Result |
| --- | --- |
| B2 numbered scenarios | **165 PASS** |
| Financial recon sample rows | **9** with variance **0.00** |
| Browser | **147/147** (0 overflow / 0 console / 0 failed) |
| ORM | List screens bounded; dashboard 342 accepted prior budget (SQLite) |
| Product defects | **None** |
| Schema | Unchanged `finance.0023` |

Evidence: `docs/verification/p022-b2/`.
