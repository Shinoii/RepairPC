from rest_framework import status
from rest_framework.response import Response

from common.api.types import JsonValue


def build_error_body(
    *,
    code: str,
    message: str,
    details: JsonValue = None,
) -> dict[str, JsonValue]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }


def success_response(
    data: JsonValue,
    *,
    status_code: int = status.HTTP_200_OK,
) -> Response:
    return Response({"data": data}, status=status_code)


def error_response(
    *,
    code: str,
    message: str,
    details: JsonValue = None,
    status_code: int = status.HTTP_400_BAD_REQUEST,
) -> Response:
    return Response(
        build_error_body(code=code, message=message, details=details),
        status=status_code,
    )
