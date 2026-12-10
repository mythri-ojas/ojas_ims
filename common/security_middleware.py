"""Request correlation and complementary security headers (P021-B6)."""

from __future__ import annotations

from django.conf import settings

from common.security_logging import new_request_id, normalize_request_id


class RequestCorrelationMiddleware:
    """Attach a server-generated request id; optionally accept a validated inbound id."""

    header_name = "HTTP_X_REQUEST_ID"
    response_header = "X-Request-ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        inbound = normalize_request_id(request.META.get(self.header_name))
        request.request_id = inbound or new_request_id()
        response = self.get_response(request)
        response[self.response_header] = request.request_id
        return response


class ApplicationSecurityHeadersMiddleware:
    """Add Permissions-Policy and CSP-Report-Only (CDN/inline residual documented).

    HSTS / nosniff / referrer / SSL redirect remain owned by Django SecurityMiddleware
    via production settings (F-HDR-02).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Do not override confidential delivery Cache-Control from B5.
        if "Permissions-Policy" not in response:
            response["Permissions-Policy"] = getattr(
                settings,
                "PERMISSIONS_POLICY",
                "camera=(), microphone=(), geolocation=(), payment=()",
            )
        csp_ro = getattr(settings, "CONTENT_SECURITY_POLICY_REPORT_ONLY", "")
        if csp_ro and "Content-Security-Policy-Report-Only" not in response:
            response["Content-Security-Policy-Report-Only"] = csp_ro
        return response
