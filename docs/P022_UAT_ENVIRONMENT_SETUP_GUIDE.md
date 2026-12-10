# P022 UAT Environment Setup Guide

**Phase:** P022-A · Decision package **D-P022-02** (environment architecture)  
**Related:** [Master Plan](P022_UAT_MASTER_PLAN.md) · [Test Data](P022_UAT_TEST_DATA_SPECIFICATION.md) · [Safety](../common/uat_safety.py)  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**

---

## 1. Architecture (accepted for planning)

| Component | Path / value | Purpose |
| --- | --- | --- |
| Settings module | `config.settings.uat` | Isolated synthetic UAT only |
| Environment marker | `OJASIMS_ENVIRONMENT=OJASIMS_ISOLATED_UAT` | Fail-closed identity |
| Flag | `UAT_ISOLATED=True` | Required by safety guards |
| Database | `.uat/uat_db.sqlite3` (SQLite) | Disposable; never Neon |
| Media | `.uat/media/` (+ `private/`) | Disposable private files |
| Credentials | `.uat/credentials.local.txt` | Local-only; gitignored |
| Safety module | `common/uat_safety.py` | Refuse unsafe seed/reset/cleanup |
| Fixtures | `apps/core/uat_fixtures.py` | Reproducible synthetic seed |
| Bind expectation | `127.0.0.1:8830` | Local-only browser UAT |
| Receipt gates | Issuance **False**; external register **False**; synthetic allowed **True** | Blocks live MOT |

`config.settings.uat` refuses to start when `DATABASE_URL` looks remote/non-sqlite (Neon, postgres URLs, etc.).

`.uat/` and `**/credentials.local.txt` are gitignored.

---

## 2. Prerequisites

1. Local clone of OjasIMS on branch containing P022-A tooling.  
2. Python virtualenv with project requirements installed.  
3. **Do not** export production `DATABASE_URL` into the shell when launching UAT.  
4. **Do not** point UAT at Neon or operational hosts.  
5. Confirm P021-BA baseline awareness: HEAD `2b36e319…`, suite **1097**, schema `finance.0023` / `accounts.0002`.

---

## 3. One-time / reset setup commands

All management commands below **must** use `--settings=config.settings.uat`.

### 3.1 Migrate disposable database

```text
python manage.py migrate --settings=config.settings.uat
```

Creates/updates schema inside `.uat/uat_db.sqlite3` only.

### 3.2 Seed synthetic data

```text
python manage.py seed_uat_synthetic --settings=config.settings.uat
```

Optional rebuild:

```text
python manage.py seed_uat_synthetic --reset --settings=config.settings.uat
```

Credentials are written to `.uat/credentials.local.txt` and **not printed** to the console.

### 3.3 Reset synthetic rows (keep schema)

```text
python manage.py reset_uat_synthetic --yes --settings=config.settings.uat
```

### 3.4 Cleanup disposable artifacts

```text
python manage.py cleanup_uat_artifacts --yes --settings=config.settings.uat
```

Also remove disposable DB file:

```text
python manage.py cleanup_uat_artifacts --yes --remove-database --settings=config.settings.uat
```

Never deletes project `media/` or `db.sqlite3`.

---

## 4. Run the isolated app (browser UAT)

```text
python manage.py runserver 127.0.0.1:8830 --settings=config.settings.uat
```

Open `http://127.0.0.1:8830/` only. Use seeded `uat_*` usernames from the credentials file.

---

## 5. Safety refusals (expected)

`assert_isolated_uat_environment` refuses when any of the following hold:

| Condition | Result |
| --- | --- |
| Settings module ≠ `config.settings.uat` | `ImproperlyConfigured` |
| Environment marker wrong | Refuse |
| `UAT_ISOLATED` false | Refuse |
| `RECEIPT_ISSUANCE_ENABLED` true | Refuse |
| External MOT register verified | Refuse |
| Non-sqlite engine or remote host / Neon fragment | Refuse |
| Target is project `db.sqlite3` | Refuse |
| `MEDIA_ROOT` ≠ disposable `.uat/media` | Refuse |

Automated unit coverage: `apps/core/tests/test_uat_safety.py` under `config.settings.test`.

---

## 6. Separation from other settings

| Module | Use |
| --- | --- |
| `config.settings.test` | Pytest / CI only (`:memory:` SQLite) |
| `config.settings.local` | Developer local (may read `.env`) — **not** UAT seed target |
| `config.settings.production` | Deploy — **not for UAT** |
| `config.settings.uat` | Isolated business UAT only |

Running `python manage.py test` with local/production settings that open Neon is **forbidden** for this programme.

---

## 7. Environment smoke checklist (placeholders)

Business scenarios remain **NOT EXECUTED**. Record smoke only:

| # | Check | Expected | Result |
| --- | --- | --- | --- |
| S1 | Import/start `config.settings.uat` with clean local env | Starts; creates `.uat/` dirs | _PENDING_ |
| S2 | `migrate --settings=config.settings.uat` | Schema on `.uat/uat_db.sqlite3` | _PENDING_ |
| S3 | Seed without UAT settings | Refused | _PENDING_ |
| S4 | `seed_uat_synthetic` under UAT settings | Users/centres/courses created; credentials file present | _PENDING_ |
| S5 | Login page on `127.0.0.1:8830` | HTTP 200 | _PENDING_ |
| S6 | `reset_uat_synthetic --yes` | Synthetic rows removed | _PENDING_ |
| S7 | Re-seed after reset | Round-trip OK | _PENDING_ |
| S8 | Receipt issuance flags | Issuance false; external register false | _PENDING_ |

Evidence file: `docs/verification/p022-a/06-environment-smoke.md` (placeholder until filled).

---

## 8. Hard statements

**BUSINESS UAT NOT EXECUTED.**  
**PRODUCTION NOT AUTHORIZED.**  
**DO NOT CONNECT UAT TOOLING TO NEON OR OPERATIONAL DATABASES.**
