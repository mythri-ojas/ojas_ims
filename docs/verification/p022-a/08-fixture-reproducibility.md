# 08 — Fixture reproducibility

Status: PASS

Procedure: seed_uat_synthetic --reset then seed_uat_synthetic again under config.settings.uat.

Observed stable counts: users 10, centres 3, UAT courses 10, batches 6, enquiries 5, admissions 4, posted payments 2.
No operational DB/media mutation. Credentials rewritten to .uat/credentials.local.txt (gitignored).
