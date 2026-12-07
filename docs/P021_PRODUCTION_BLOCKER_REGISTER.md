# P021 Production Blocker Register

**Date:** 7 December 2026

| Blocker ID | Description | Finding / req | Evidence now | Required action | Acceptance evidence | Role | Earliest phase | Go-live |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PB-01 | PostgreSQL concurrency/EXPLAIN | F-PG-01 / SR13/35 | SQLite only | Isolated PG verify per plan | Lock contention tests pass | Eng/Ops | Infra verify | Blocks prod |
| PB-02 | Durable private storage | F-FILE-01 / FS40 | Local private FS | Provision private object storage | Download authZ on prod storage | Ops | Infra | Blocks prod |
| PB-03 | Deployed HTTPS + trusted proxy | AP HTTPS | Settings only | Configure proxy/TLS | External HTTPS probe | Ops | Deploy prep | Blocks prod |
| PB-04 | Deployed HSTS | F-HDR-02 | App config 300s | Verify response headers | Live HSTS header capture | Ops | Deploy prep | Blocks prod |
| PB-05 | Production log shipping/monitoring | F-LOG-01 | App LOGGING | Ship + alert | Alert test | Ops | Ops | Blocks prod |
| PB-06 | DB backup/restore verify | AP backup | Plan docs | Configure + restore drill | Restore report | Ops | Ops | Blocks prod |
| PB-07 | Private storage backup/restore | F-FILE-01 | Plan docs | Backup + restore drill | Restore report | Ops | Ops | Blocks prod |
| PB-08 | External MOT register + cutover | Receipt gates | Defaults False | Director-approved cutover | External register verified + next MOT | Director/Ops | Cutover | Blocks live receipts |
| PB-09 | Business UAT sign-off | P022 | Handover only | Execute P022 | UAT sign-off | Business | P022 | Blocks prod |
| PB-10 | Explicit deploy authorization | SR38 | Not granted | Written authorization | Deploy ticket | Director | Post-UAT | Blocks prod |
| PB-11 | Dependency continuous monitoring | F-DEP-01 | Point-in-time clean | Establish cadence | Monitoring record | Ops/Eng | Ops | Soft blocker |
