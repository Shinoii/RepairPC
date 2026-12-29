import logging

from django.db import DatabaseError, connection
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api.responses import error_response, success_response

logger = logging.getLogger(__name__)


class HealthView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    @extend_schema(responses={200: OpenApiTypes.OBJECT, 503: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            logger.exception("Database health check failed")
            return error_response(
                code="service_unavailable",
                message="Сервис временно недоступен.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return success_response({"status": "ok"})
