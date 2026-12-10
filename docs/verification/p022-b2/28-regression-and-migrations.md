# 28 Regression and migrations

Status: PASS

- `manage.py check --settings=config.settings.test`: no issues
- `makemigrations --check --dry-run`: no changes
- Schema freeze: `finance.0023` / `accounts.0002`
- Full suite: **1119 passed** (B1 baseline **1110**; delta **+9**)
- DATABASES override warnings from UAT safety tests retained (justified)
