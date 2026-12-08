# 05 — Environment isolation

Status: PASS

Settings: config.settings.uat
Marker: OJASIMS_ISOLATED_UAT
DB: .uat/uat_db.sqlite3 (disposable)
Media: .uat/media/
Guards: common.uat_safety.assert_isolated_uat_environment
Receipt: ISSUANCE False, EXTERNAL False, SYNTHETIC True
No .env mutation. No Neon.
