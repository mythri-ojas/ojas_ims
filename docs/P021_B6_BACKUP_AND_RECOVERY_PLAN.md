# P021-B6 — Backup and Recovery Plan (requirements — not provisioned)

## Scope to protect

PostgreSQL data; private expense attachments; payment proofs; financial histories; receipt snapshots; sequences; config; deployment version; secret recovery procedures.

## Planning targets (unverified)

- RPO: 24 hours or better  
- RTO: 4 hours or better  

SQLite local restore does **not** prove PostgreSQL recovery. Neon/point-in-time drills remain PENDING. No production backups created in B6.
