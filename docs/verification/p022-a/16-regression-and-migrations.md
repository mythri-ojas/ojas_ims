# 16 — Regression and migrations

manage.py check --settings=config.settings.test: PASS (0 issues)
makemigrations --check --dry-run --settings=config.settings.test: PASS (No changes detected)
UAT migrate (config.settings.uat): applied through finance.0023 / accounts.0002
Full pytest: 1101 passed (see REGRESSION.md)
git diff --check: clean for authorized files
