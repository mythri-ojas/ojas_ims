"""Safe branded HTTP error responses (P021-B6)."""

from django.shortcuts import render


def _render_error(request, status: int, title: str, message: str):
    context = {
        "page_title": title,
        "error_status": status,
        "error_title": title,
        "error_message": message,
        "request_id": getattr(request, "request_id", None),
    }
    return render(request, "errors/error.html", context, status=status)


def bad_request(request, exception=None):  # noqa: ARG001
    return _render_error(
        request,
        400,
        "Bad request",
        "The request could not be understood. Please go back and try again.",
    )


def permission_denied(request, exception=None):  # noqa: ARG001
    return _render_error(
        request,
        403,
        "Access denied",
        "You do not have permission to view this page.",
    )


def page_not_found(request, exception=None):  # noqa: ARG001
    return _render_error(
        request,
        404,
        "Page not found",
        "The page you requested could not be found.",
    )


def server_error(request):
    return _render_error(
        request,
        500,
        "Something went wrong",
        "An unexpected error occurred. Please try again later.",
    )


def csrf_failure(request, reason=""):  # noqa: ARG001
    return _render_error(
        request,
        403,
        "Security check failed",
        "Your session security token was missing or invalid. Refresh the page and try again.",
    )
