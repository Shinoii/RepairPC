from django.http import HttpRequest, JsonResponse

from common.api.responses import build_error_body


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return JsonResponse(
        build_error_body(code="not_found", message="Ресурс не найден."),
        status=404,
    )


def server_error(request: HttpRequest) -> JsonResponse:
    return JsonResponse(
        build_error_body(code="internal_error", message="Внутренняя ошибка сервера."),
        status=500,
    )
