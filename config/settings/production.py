from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

ALLOWED_HOSTS = env.list(  # noqa: F405
    "DJANGO_ALLOWED_HOSTS",
    default=[],
)

CSRF_TRUSTED_ORIGINS = env.list(  # noqa: F405
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=[],
)

SECURE_SSL_REDIRECT = True
# Render (and similar) terminate TLS and forward proto — only trust this header
# when the application is not exposed directly to the public internet.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# F-HDR-02 — staged HSTS rollout (initial verification window).
# includeSubDomains / preload remain disabled until all subdomains and eligibility
# are operationally verified (see P021_B6_SECURITY_HEADER_POLICY.md).
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=300)  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

# Report-Only until Bootstrap CDN / inline shell script are vendored (F-HDR-01 / P8).
# Enforcement would require material frontend redesign or unsafe-inline.
CONTENT_SECURITY_POLICY_REPORT_ONLY = (
    "default-src 'self'; "
    "script-src 'self' https://cdn.jsdelivr.net; "
    "style-src 'self' https://cdn.jsdelivr.net; "
    "font-src 'self' https://cdn.jsdelivr.net data:; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)

# Fail fast in production if the database URL is missing.
DATABASES = {
    "default": env.db("DATABASE_URL"),  # noqa: F405
}

_database = DATABASES["default"]
if _database.get("ENGINE") != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Production DATABASE_URL must use PostgreSQL.")
if not _database.get("NAME"):
    raise ImproperlyConfigured("Production DATABASE_URL must name a database.")

_options = dict(_database.get("OPTIONS") or {})
_sslmode = str(_options.get("sslmode") or "").strip().lower()
if _sslmode in {"disable", "allow", "prefer"}:
    raise ImproperlyConfigured("Production PostgreSQL connections must require SSL.")
if not _sslmode:
    _options["sslmode"] = "require"
    _database["OPTIONS"] = _options
elif _sslmode not in {"require", "verify-ca", "verify-full"}:
    raise ImproperlyConfigured("Production PostgreSQL sslmode is not accepted.")

_database["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=60)  # noqa: F405
_database["CONN_HEALTH_CHECKS"] = True

_render_host = env("RENDER_EXTERNAL_HOSTNAME", default="").strip()  # noqa: F405
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, _render_host]
if _render_host:
    _render_origin = f"https://{_render_host}"
    if _render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS = [*CSRF_TRUSTED_ORIGINS, _render_origin]

# Render terminates TLS and forwards the client address through one proxy hop.
AUTH_TRUST_X_FORWARDED_FOR = env.bool(  # noqa: F405
    "AUTH_TRUST_X_FORWARDED_FOR",
    default=True,
)
AUTH_TRUSTED_PROXY_COUNT = env.int("AUTH_TRUSTED_PROXY_COUNT", default=1)  # noqa: F405

# Hosted validation keeps operational receipt issuance disabled.
RECEIPT_ISSUANCE_ENABLED = False
RECEIPT_EXTERNAL_REGISTER_VERIFIED = False
RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED = False

# Render Free Tier local disk is ephemeral. Do not accept operational uploads
# until durable private storage is explicitly configured.
PRIVATE_STORAGE_DURABLE = env.bool("PRIVATE_STORAGE_DURABLE", default=False)  # noqa: F405
PRIVATE_UPLOADS_ENABLED = bool(PRIVATE_STORAGE_DURABLE) and env.bool(  # noqa: F405
    "PRIVATE_UPLOADS_ENABLED",
    default=False,
)

# Production fail-closed configuration guards (synthetic checks in B6 tests).
_FORBIDDEN_SECRET_FRAGMENTS = (
    "test-only-secret-key",
    "insecure",
    "changeme",
    "django-insecure",
)
_secret = SECRET_KEY  # noqa: F405
if not _secret or len(_secret) < 40:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set to a strong production value.")
if any(frag in _secret.lower() for frag in _FORBIDDEN_SECRET_FRAGMENTS):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY appears to be a development/test secret.")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be explicitly configured in production.")
if "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("Wildcard ALLOWED_HOSTS is not permitted in production.")
if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "DJANGO_CSRF_TRUSTED_ORIGINS must be explicitly configured in production."
    )
for origin in CSRF_TRUSTED_ORIGINS:
    if not origin.startswith("https://"):
        raise ImproperlyConfigured(
            "Production CSRF_TRUSTED_ORIGINS entries must use https://."
        )
