from django import template

from common.branding import get_branding as load_branding

register = template.Library()


@register.simple_tag
def get_branding():
    """Expose centralized branding constants to templates."""
    return load_branding()


@register.inclusion_tag("includes/branding.html")
def branding_mark(variant="sidebar"):
    """Render a reusable branding mark for shell and future surfaces.

    Variants:
    - ``sidebar``: official logo, product name, collapsed compact mark
    - ``topbar``: compact product text for the mobile topbar
    - ``auth``: login branding panel with logo and product identity
    - ``text``: text-only identity (fallback / future documents)
    - ``logo``: logo image with text fallback (receipts, reports later)
    """
    return {
        "branding": load_branding(),
        "variant": variant or "sidebar",
    }
