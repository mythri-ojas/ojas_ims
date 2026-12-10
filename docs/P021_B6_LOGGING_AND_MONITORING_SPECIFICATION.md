# P021-B6 — Logging and Monitoring Specification

## Architecture

- Explicit Django `LOGGING` dict (stdout StreamHandler).
- Loggers: `ojasims.application`, `.security`, `.authentication`, `.authorization`, `.finance`, `.storage`.
- `SensitiveDataFilter` defense-in-depth redaction.
- Structured single-line events via `common.security_logging.log_security_event`.

## Event fields

`event`, `outcome`, `request_id`, `method`, `path`, optional `actor_id`, `object_type`, `object_id`, `reason`, `status`.

## Never intentionally log

Passwords, secrets, DB URLs with credentials, session/CSRF tokens, private file bytes, full financial payloads.

## Production shipping

Application emits to stdout/stderr for the platform. Central collection, alerting, and retention remain **ops PENDING**.
