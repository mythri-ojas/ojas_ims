# 05 — ORM, migrations, regression

## ORM (`orm-measurements.txt`)

| Path | Queries |
| --- | --- |
| `record_login_failure` | 12 |
| `is_login_allowed` | 4 |
| Successful login POST | 19 |
| Authenticated dashboard GET | 59 |

Activity stamping is throttled (≥60s) so list/dashboard query budgets remain intact.

## Migrations

- Additive: `accounts.0002_login_throttle_foundation`
- Upgrade path verified: `accounts.0001` → `accounts.0002` OK on isolated SQLite
- `makemigrations --check --dry-run` under `config.settings.test`: No changes detected
- Financial schema unchanged (`finance.0022`)

## Regression

| Command | Result |
| --- | --- |
| `manage.py check --settings=config.settings.test` | OK (0 issues) |
| `python -m pytest -q` | **1049 passed** |
| `git diff --check` | clean |
