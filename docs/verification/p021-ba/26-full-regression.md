# Full regression

- `python manage.py check --settings=config.settings.test` — OK
- `makemigrations --check --dry-run` — No changes
- `python -m pytest -q` with DATABASE_URL cleared — **1097 passed**
- B6 baseline 1096; delta +1 BA acceptance test
- `git diff --check` — clean for staged BA paths
