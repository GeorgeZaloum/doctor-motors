"""The list envelope `{success, data, pagination}`. A list view sets `pagination_class = EnvelopePagination`,
which also declares `page`/`page_size` and the typed envelope in the API schema, so the one generated
contract between backend and frontend covers paging too. Generic: no module, no business rule."""
from collections.abc import Callable, Sequence

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

class EnvelopePagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            "success": True,
            "data": data,
            "pagination": {
                "count": self.page.paginator.count,
                "page": self.page.number,
                "pages": self.page.paginator.num_pages,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
            },
        })

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "data": schema,
                "pagination": {
                    "type": "object",
                    "properties": {
                        "count": {"type": "integer"},
                        "page": {"type": "integer"},
                        "pages": {"type": "integer"},
                        "next": {"type": "string", "format": "uri", "nullable": True},
                        "previous": {"type": "string", "format": "uri", "nullable": True},
                    },
                    "required": ["count", "page", "pages", "next", "previous"],
                },
            },
            "required": ["success", "data", "pagination"],
        }


def paginated_response(view, request, queryset, serializer_class, *,
                       enrich: Callable[[Sequence], Sequence] | None = None) -> Response:
    """Paginate, then let a service enrich only the current page (the in-memory stitching step:
    one batch call per foreign module for the whole page, never one call per row)."""
    paginator = EnvelopePagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    rows = enrich(page) if enrich is not None else page
    return paginator.get_paginated_response(serializer_class(rows, many=True).data)
