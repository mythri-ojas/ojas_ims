"""Centralized OjasIMS product and company branding constants.

Templates read these values through the ``branding`` templatetags.
Replace the logo path here when a future Institute Settings feature
supplies a validated upload; do not scatter hardcoded brand strings
across templates.
"""

from types import MappingProxyType

# Official original asset (preserved; do not overwrite).
LOGO_ORIGINAL_STATIC_PATH = "images/branding/mythri-ojas-logo.jpg"

# UI derivative: same square lockup, 256×256 JPEG for shell surfaces.
LOGO_STATIC_PATH = "images/branding/mythri-ojas-logo-256.jpg"

# Product mark for collapsed chrome and favicon (not a cropped company logo).
FAVICON_STATIC_PATH = "images/branding/ojasims-favicon.svg"
COMPACT_MARK = "OJ"

BRANDING = MappingProxyType(
    {
        "app_name": "OjasIMS",
        "app_full_name": "Ojas Institute Management System",
        "company_name": "Mythri Ojas Technologies Private Limited",
        "company_short_name": "Mythri Ojas",
        "company_display_name": "Mythri Ojas Technologies",
        "logo_static_path": LOGO_STATIC_PATH,
        "logo_original_static_path": LOGO_ORIGINAL_STATIC_PATH,
        "logo_alt": "Mythri Ojas Technologies",
        "favicon_static_path": FAVICON_STATIC_PATH,
        "compact_mark": COMPACT_MARK,
        "release_label": "Release 1",
        # B1 remains open; preserve the P004 shell spelling until approved.
        "centre_label": "Anantapuramu",
    }
)


def get_branding():
    """Return the immutable branding mapping for templates and tests."""
    return BRANDING
