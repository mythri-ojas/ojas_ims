# 06 — Environment smoke

**Phase:** P022-A  
**Baseline HEAD:** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Parent:** `d6ae10dd46ec647a5b92ac1a2a63cbe6e3eaa375`  
**Branch:** `feature_1` (ahead 3 at planning start)  
**Schema:** `finance.0023 / accounts.0002`  
**P021-BA regression:** **1097 passed**  
**Business UAT:** **NOT EXECUTED**  
**Production:** **NOT AUTHORIZED**  
**PB-01…PB-11:** **OPEN**

**Business UAT:** **NOT EXECUTED**  
**Purpose:** Isolation and disposable seed round-trip only.

| # | Check | Expected | Result | Notes |
| --- | --- | --- | --- | --- |
| S1 | Start `config.settings.uat` (no remote DATABASE_URL) | Starts; `.uat/` present | _PENDING_ | |
| S2 | `migrate --settings=config.settings.uat` | Schema on `.uat/uat_db.sqlite3` | _PENDING_ | |
| S3 | Seed under non-UAT settings | Refused by `uat_safety` | _PENDING_ | |
| S4 | `seed_uat_synthetic --settings=config.settings.uat` | Synthetic rows + credentials file | _PENDING_ | Do not paste passwords |
| S5 | `runserver 127.0.0.1:8830 --settings=config.settings.uat` | Login HTTP 200 | _PENDING_ | |
| S6 | Receipt flags | Issuance False; external register False | _PENDING_ | |
| S7 | `reset_uat_synthetic --yes` | Synthetic rows cleared | _PENDING_ | |
| S8 | Re-seed after reset | Round-trip OK | _PENDING_ | |

Commands reference: `docs/P022_UAT_ENVIRONMENT_SETUP_GUIDE.md`.
