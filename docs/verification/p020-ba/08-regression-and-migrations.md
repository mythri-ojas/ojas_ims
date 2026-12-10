# 08 — Regression and Migrations

## Commands (isolated)

```
DATABASE_URL=
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py showmigrations --settings=config.settings.test
python -m pytest -q
git diff --check
```

## Expected migration baseline

Latest finance migration: **`finance.0022`**  
`makemigrations --check --dry-run` → No changes detected.

## Baseline vs BA

| Item | B6/B6A | P020-BA |
| --- | --- | --- |
| Suite | 1022 passed | **1024 passed** |
| Matrix | 220 | **400** |
| E2E | A–Y | **A–AH (34)** |
| Browser | 126 | **196** (0 overflow, 0 console) |

Stale `DATABASE_URL` cleared for acceptance runs. Neon not accessed. See `REGRESSION.txt`.
