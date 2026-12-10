# P022-B3 Evidence — 36-regression-and-migrations.md

**Status:** PASS
**Human review:** PENDING HUMAN REVIEW
**Production:** NOT AUTHORIZED

`manage.py check --settings=config.settings.test`: no issues.
`makemigrations --check --dry-run --settings=config.settings.test`: no changes.
Isolated UAT database applied migrations through `finance.0023` and `accounts.0002`.
Schema freeze: `finance.0023` / `accounts.0002`. No product migration in B3.

Full regression under `config.settings.test`: collected **1126**, passed **1126**, failed **0**, skipped **0**, errors **0**, warnings **2**, subtests passed **1578**, duration **280.30s**. B2 baseline **1119**. Delta **+7**. Engine SQLite.

A prior full-suite run inherited `config.settings.uat` and failed two environment-sensitive checks (`RECEIPT_VOID_INTEGRATION_READY` and makemigrations check). That run is not the accepted regression result. The same checks passed under `config.settings.test`.
