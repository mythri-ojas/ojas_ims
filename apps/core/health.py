"""Minimal liveness endpoint (P021-B6). No secrets or dependency inventories."""

from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health_live(request):
    """Liveness only — does not probe database or private storage."""
    payload = {"status": "ok"}
    request_id = getattr(request, "request_id", None)
    if request_id:
        payload["request_id"] = request_id
    return JsonResponse(payload)
