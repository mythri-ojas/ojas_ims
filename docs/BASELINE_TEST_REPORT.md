# Baseline Test Report

**Task:** OjasIMS-R1-P002  
**Date:** 25 November 2026  
**Interpreter:** `.venv\Scripts\python.exe`  
**Settings:** `config.settings.test`  
**Database contacted:** none outside the process. The test database was destroyed at the end.

## Isolation check

Before any management command, Django was started with `DJANGO_SETTINGS_MODULE=config.settings.test` and only these non-secret values were printed:

| Setting | Value |
| --- | --- |
| `DATABASES["default"]["ENGINE"]` | `django.db.backends.sqlite3` |
| `DATABASES["default"]["NAME"]` | `:memory:` |
| Host key present and non-empty | False |
| `DEBUG` | False |
| `AUTH_USER_MODEL` | `accounts.User` |

`config/settings/test.py` sets placeholder environment variables with `setdefault` and then replaces `DATABASES` after importing base settings. `django-environ` parses `DATABASE_URL` into a dict. It does not open a connection during import. The final configuration has no host. `.env` stayed unread by this report. No credential was printed.

The test runner reported the database as `file:memorydb_default?mode=memory&cache=shared` and destroyed it. `test_db.sqlite3` was not created.

## Commands

### `python --version`

Executed as `.venv\Scripts\python.exe --version`.

- Status: success, exit 0
- Output: Python 3.14.3
- Tests: not applicable

The Render blueprint requests Python 3.13.9. This run did not use 3.13. The suite still passed on 3.14.3.

### `python -m django --version`

Executed as `.venv\Scripts\python.exe -m django --version`.

- Status: success, exit 0
- Output: 5.2.17
- Matches `requirements/base.txt`

### `python manage.py check --settings=config.settings.test`

- Status: success, exit 0
- Output: `System check identified no issues (0 silenced).`
- Tests discovered: 0 (this command does not run tests)
- Warnings: none printed

### `python manage.py makemigrations --check --dry-run --settings=config.settings.test`

- Status: success, exit 0
- Output: `No changes detected`
- Migration files written: none
- Tests discovered: 0
- Warnings: none printed

Models and existing migrations agree. Apps without models (`batches`, `admissions`, `finance`, `certificates`, `reports`, `audit`, `core`) correctly have no migration directories.

### `python manage.py test --settings=config.settings.test --verbosity=2`

- Status: success, exit 0
- Tests discovered: 30
- Passed: 30
- Failed: 0
- Skipped: 0
- Duration: 0.472 seconds
- Warnings: none printed
- Failure reasons: none
- Corrective action: none for this suite

The runner applied migrations, including `courses.0002_seed_default_courses` and `enquiries.0001_initial`, to the in-memory database, then destroyed it. A second system check at the end of the run also reported no issues.

All 30 tests live under `apps/enquiries/tests/`:

| Module | Count | Result |
| --- | --- | --- |
| `test_forms.py` | 9 | ok |
| `test_models.py` | 6 | ok |
| `test_views.py` | 8 | ok |
| `test_permissions.py` | 4 | ok |
| `test_validators.py` | 3 | ok |

Empty `tests.py` files in the other apps added no tests.

## Not executed

- `manage.py test` without `--settings=config.settings.test` (that path uses local settings and `DATABASE_URL`)
- `migrate` or `makemigrations` without `--check --dry-run`
- pytest (the task specified Django’s test runner; `pytest.ini` points at the same test settings)
- Browser checks at 320, 375, 390, 768, 1024, 1440, and 1920 px
- Any command against Neon or Render

Browser checks were skipped because `runserver` uses `config.settings.local`, which reads `DATABASE_URL`. That is not an isolated database. No browser package was installed.

## Source tree after the run

Application Python, templates, CSS, settings, and migrations were not edited. Git status after the run showed the same untracked documentation, engineering guidelines, and logo tree as before the commands, plus the new review documents from this task.
