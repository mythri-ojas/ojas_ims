# P022-BA Business Acceptance Package

**Organization:** Mythri Ojas Technologies Private Limited  
**Product:** OjasIMS Release 1  
**Human business acceptance:** PENDING REVIEW  
**Production:** NOT AUTHORIZED  

Reviewers have not been assigned by this package. No signature is recorded.

## Application scope

Release 1 covers institute operations, student finance, expenses, recurring expenses, faculty compensation, unified financial reporting, Centre authorization, and application security. Deferred items remain excluded.

## Completed modules

Authentication, dashboard, enquiries, follow-ups, courses, faculty, batches, admissions, payments, fee changes, reversals, synthetic receipts, fee schedules, dues, fee follow-ups, promises, closure reviews, expenses, approvals, settlements, reimbursements, retrospective recognition, recurring expenses, faculty compensation, entitlements, payouts, unified reports, Centre membership, private attachments, and responsive screens.

## Synthetic UAT startup

Use only the isolated environment. Do not use operational records.

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.uat"
python manage.py migrate --settings=config.settings.uat --noinput
python manage.py seed_uat_synthetic --reset --settings=config.settings.uat
python manage.py runserver 127.0.0.1:8830 --settings=config.settings.uat
```

Credentials are written to the disposable `.uat/credentials.local.txt` file by the seed command. Do not commit that file. After review:

```powershell
python manage.py cleanup_uat_artifacts --yes --remove-database --settings=config.settings.uat
```

## Role-based review

Review Director, Admin, Manager, Counsellor, Finance, Coordinator, and Receptionist access. Confirm that hidden actions are also denied by direct URL. Confirm Centre switching stays within authorized memberships.

## Representative daily workflows

1. Sign in as an authorized synthetic user.
2. Create an enquiry and record a follow-up.
3. Convert the enquiry to an admission as Manager, Admin, or Director.
4. Collect an initial payment and a later payment as Admin or Finance.
5. Review outstanding fees and create a fee follow-up.
6. Create an expense as Manager, approve it as Director or Admin, and pay it as Finance.
7. Approve a faculty entitlement as Admin or Director and record a faculty payout as Finance.
8. Review the dashboard and finance reports as Director.
9. Sign out with the logout form.

## Student financial examples

Accepted B4 reconciliation recorded valid student collections of 200000.00 before reversal and 190000.00 after reversal. Outstanding distribution totalled 75000.00 before reversal. Sampled B2 variance was 0.00.

## Expense and faculty examples

Accepted B3 reconciliation kept faculty compensation separate from ordinary expenses. Vendor settlement, employee reimbursement, retrospective recognition, expense reversal, and faculty payout reversal were reconciled with variance 0.00.

## Management reporting

Finance reports separate collections, ordinary expense payments, faculty payouts, recorded outflows, and the collection-outflow difference. The difference is not earnings, bank balance, or cash available. Centre-selected student metrics remain unavailable where student Centre attribution is absent.

## Known limitations

Operational MOT receipts are disabled. Operational fee schedules are not activated. Student finance remains organization-level because historical Centre attribution is not inferred. Complete WCAG certification is not claimed. PostgreSQL performance is not claimed from SQLite.

## Deferred functionality

MFA, SSO, student Centre backfill, historical as-of reporting, UF-DIFF-RP, financial exports, general ledger, profit and loss, payroll, payment gateway integration, automatic reminders, and faculty payout proof uploads.

## Deferred verification

Seven-width browser coverage after B3, ORM populations of 500 and 1000 after B3, extended accessibility measurement, and all production infrastructure checks.

## Production infrastructure blockers

PB-01 through PB-11 remain OPEN. See `docs/P022_BA_PRODUCTION_READINESS_AND_BLOCKERS.md`.

## Defect reporting

Record defects with module, severity, steps, expected result, actual result, and evidence. Critical and high defects block business acceptance. Do not waive security or financial integrity defects.

## Business acceptance checklist

- [ ] In-scope modules reviewed with synthetic data
- [ ] Role restrictions reviewed
- [ ] Student finance examples reviewed
- [ ] Expense and faculty examples reviewed
- [ ] Management reports reviewed
- [ ] Deferred functionality understood
- [ ] Production remains unauthorized
- [ ] Decision recorded below

## Unsigned approval template

Acceptance options: ACCEPTED; ACCEPTED WITH APPROVED CONDITIONS; REJECTED; PENDING REVIEW.

Current recorded status: **PENDING REVIEW**

| Role | Name | Decision | Conditions | Date | Signature |
| --- | --- | --- | --- | --- | --- |
| Business reviewer | | | | | |
| Director | | | | | |

No reviewer name, date, condition, or signature is recorded by this technical consolidation.
