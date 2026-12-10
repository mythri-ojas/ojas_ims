# 10 — Regression & Production Safety

## Commands

```
DATABASE_URL=
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py showmigrations --settings=config.settings.test
python -m pytest -q
git diff --check
```

## Expected

| Gate | Expected |
| --- | --- |
| System check | 0 issues |
| Migrations | No changes; latest `finance.0022` |
| Pytest | **1024 collected / 1024 passed** (~1706s; docs-only delta 0) |
| Issuance | base False / external False / VOID True / synthetic False |
| Test overrides | VOID False / synthetic True |
| pip-audit | No known vulnerabilities found (point-in-time) |

Final counts recorded in `REGRESSION.txt`.

## Safety

No Neon access, no `.env` edits, no push/deploy, no live MOT, no new migrations, no remediation code in P021-A.
