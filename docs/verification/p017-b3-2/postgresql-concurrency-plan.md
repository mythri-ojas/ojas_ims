# P017-B3.2 — PostgreSQL concurrency readiness (not executed)

Isolated future tests (not Neon / not production):

1. Two concurrent creations for the same admission → one OPEN succeeds; other ValidationError/IntegrityError mapped safely; at most one FUP consumed.
2. Concurrent creations for different admissions sharing annual sequence → distinct sequential numbers; no gaps required beyond rollback semantics.
3. Concurrent first-year FeeFollowUpSequence initialization → unique(year) + IntegrityError retry + select_for_update.
4. Creation concurrent with final settling payment → outstanding revalidated under admission lock; creation rejected if zero.
5. Creation concurrent with admission cancellation → rejected for non-ACTIVE.
6. Concurrent reassignment of same task → stale expected_assignment_history_id rejects loser.
7. Concurrent metadata update and reassignment → admission then follow-up lock order; stale change-event id rejects.
8. Owner deactivation concurrent with assignment → FC05 dynamic; no auto-reassign.

Lock order: Admission → FeeFollowUp → FeeFollowUpSequence (create only) → history/change-event inserts.

SQLite tests do NOT prove PostgreSQL concurrency.
