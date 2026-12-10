# P020-B1A Verification — Consolidated Foundation Acceptance

**Decision:** C85  
**Matrix:** 120 embedded scenarios (ARC/AUT/CTR/DAT/ENV/DOM/FIN/SEC/ORM)  
**E2E service workflows:** A–O (15)  
**Browser:** NOT APPLICABLE (no UI in B1)  
**Schema freeze:** `finance.0022`

## Commands

```
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python -m pytest apps/finance/tests/test_unified_financial_reporting_b1.py apps/finance/tests/test_unified_financial_reporting_b1a_acceptance.py -q
python -m pytest -q
```

Record full-suite counts in `REGRESSION.txt` after consolidated run.

## Production

NOT AUTHORIZED. Do not push/merge/deploy. P020-B2 not started.
