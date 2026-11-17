from django.core.paginator import Paginator


DEFAULT_PAGE_SIZE = 10


def paginate_queryset(request, queryset, per_page=DEFAULT_PAGE_SIZE):
    """Return a Django Page object for the current request."""
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))
