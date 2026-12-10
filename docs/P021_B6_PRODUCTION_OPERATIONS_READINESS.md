# P021-B6 — Production Operations Readiness

## Ready at application layer

- HSTS + cookie Secure + SSL redirect config  
- Explicit LOGGING + redaction  
- Health liveness `/health/live/`  
- Deploy check with justified HSTS subdomain/preload warnings  

## Still PENDING (ops / infra)

- Deployed HTTPS/HSTS verification behind live proxy  
- Log shipping / monitoring accounts  
- Durable private storage (F-FILE-01)  
- PostgreSQL concurrency (F-PG-01)  
- Backup/restore drills  
- P021-BA consolidated security acceptance  
- Production deployment authorization  
