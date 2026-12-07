"""Private filesystem storage for expense attachments (D-P018-20 / P021-B5)."""

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def _reject_public_url(self, name):  # noqa: ANN001
    """Confidential files are delivered only through authorized views."""
    raise ValueError(
        "Private expense attachments do not have public URLs; "
        "use the authorized download endpoint."
    )


# Preserve FileSystemStorage + base_url=None deconstruct signature (no AlterField).
# Django would otherwise treat None as MEDIA_URL for .url(); we override .url instead.
private_expense_storage = FileSystemStorage(
    location=settings.MEDIA_ROOT / "private",
    base_url=None,
)
private_expense_storage.url = _reject_public_url.__get__(
    private_expense_storage, FileSystemStorage
)
