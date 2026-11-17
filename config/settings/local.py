from .base import *

DEBUG = True

ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

# Local media/static convenience; WhiteNoise still works if used.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
