from collections.abc import Sequence

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from common.api.types import JsonValue


class ApiPageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data: Sequence[JsonValue]) -> Response:
        page = self.page
        request = self.request
        assert page is not None
        assert request is not None
        return Response(
            {
                "data": list(data),
                "meta": {
                    "pagination": {
                        "page": page.number,
                        "page_size": self.get_page_size(request),
                        "total_items": page.paginator.count,
                        "total_pages": page.paginator.num_pages,
                    }
                },
            }
        )

    def get_paginated_response_schema(self, schema: dict[str, object]) -> dict[str, object]:
        return {
            "type": "object",
            "required": ["data", "meta"],
            "properties": {
                "data": {
                    "type": "array",
                    "items": schema,
                },
                "meta": {
                    "type": "object",
                    "required": ["pagination"],
                    "properties": {
                        "pagination": {
                            "type": "object",
                            "required": [
                                "page",
                                "page_size",
                                "total_items",
                                "total_pages",
                            ],
                            "properties": {
                                "page": {"type": "integer"},
                                "page_size": {"type": "integer"},
                                "total_items": {"type": "integer"},
                                "total_pages": {"type": "integer"},
                            },
                        }
                    },
                },
            },
        }
