import logging
from typing import cast

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from common.api.responses import build_error_body
from common.api.types import JsonValue

logger = logging.getLogger(__name__)

_STATUS_ERRORS: dict[int, tuple[str, str]] = {
    status.HTTP_400_BAD_REQUEST: ("validation_error", "Переданные данные некорректны."),
    status.HTTP_401_UNAUTHORIZED: ("not_authenticated", "Требуется аутентификация."),
    status.HTTP_403_FORBIDDEN: ("permission_denied", "Недостаточно прав для выполнения операции."),
    status.HTTP_404_NOT_FOUND: ("not_found", "Ресурс не найден."),
    status.HTTP_405_METHOD_NOT_ALLOWED: ("method_not_allowed", "Метод не поддерживается."),
    status.HTTP_409_CONFLICT: ("conflict", "Конфликт состояния ресурса."),
    status.HTTP_429_TOO_MANY_REQUESTS: ("rate_limited", "Слишком много запросов."),
}

_INTERNAL_ERROR: tuple[str, str] = ("internal_error", "Внутренняя ошибка сервера.")


def _classify_exception(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, exceptions.AuthenticationFailed):
        return ("authentication_failed", "Не удалось аутентифицироваться.")
    if isinstance(exc, exceptions.NotAuthenticated):
        return _STATUS_ERRORS[status.HTTP_401_UNAUTHORIZED]
    if isinstance(exc, exceptions.PermissionDenied):
        return _STATUS_ERRORS[status.HTTP_403_FORBIDDEN]
    if isinstance(exc, exceptions.ValidationError):
        return _STATUS_ERRORS[status.HTTP_400_BAD_REQUEST]
    if isinstance(exc, (exceptions.NotFound, Http404)):
        return _STATUS_ERRORS[status.HTTP_404_NOT_FOUND]
    if isinstance(exc, exceptions.MethodNotAllowed):
        return _STATUS_ERRORS[status.HTTP_405_METHOD_NOT_ALLOWED]
    if isinstance(exc, exceptions.Throttled):
        return _STATUS_ERRORS[status.HTTP_429_TOO_MANY_REQUESTS]
    if isinstance(exc, exceptions.APIException):
        error_code = getattr(exc, "default_code", "api_error")
        if exc.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
            return _INTERNAL_ERROR
        mapped = _STATUS_ERRORS.get(exc.status_code)
        if mapped is not None:
            return mapped
        return (str(error_code), "Не удалось выполнить запрос.")
    return _INTERNAL_ERROR


def api_exception_handler(exc: Exception, context: dict[str, object]) -> Response:
    response = drf_exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        code, message = _INTERNAL_ERROR
        return Response(
            build_error_body(code=code, message=message),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    status_code = response.status_code
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        logger.error("API responded with server error %s", status_code, exc_info=exc)
        code, message = _INTERNAL_ERROR
        details: JsonValue = None
    else:
        code, message = _classify_exception(exc)
        details = (
            cast(JsonValue, response.data) if isinstance(exc, exceptions.ValidationError) else None
        )

    return Response(
        build_error_body(code=code, message=message, details=details),
        status=status_code,
        headers=dict(response.headers),
    )
