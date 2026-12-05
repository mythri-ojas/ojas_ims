"""Private filesystem storage for expense attachments (D-P018-20)."""

from django.conf import settings
from django.core.files.storage import FileSystemStorage

private_expense_storage = FileSystemStorage(
    location=settings.MEDIA_ROOT / "private",
    base_url=None,
)