# 15 — Regression and Migrations

```
python manage.py check --settings=config.settings.test  → OK
python manage.py makemigrations --check --dry-run --settings=config.settings.test → No changes detected
python -m pytest -q → 1066 passed
```

Baseline B2: 1057 passed. Delta: +9 (B3 unit + acceptance modules).  
Schema unchanged: `accounts.0002`, `finance.0022`.
