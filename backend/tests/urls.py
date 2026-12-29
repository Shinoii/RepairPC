from django.urls import path
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAdminUser, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api.pagination import ApiPageNumberPagination
from common.api.responses import success_response
from common.api.types import JsonValue


class ProtectedView(APIView):
    permission_classes: list[type[BasePermission]] = [IsAuthenticated]  # noqa: RUF012

    def get(self, request: Request) -> Response:
        return success_response({"ok": True})


class AdminOnlyView(APIView):
    permission_classes: list[type[BasePermission]] = [IsAdminUser]  # noqa: RUF012

    def get(self, request: Request) -> Response:
        return success_response({"ok": True})


class ValidationErrorView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    def post(self, request: Request) -> Response:
        raise ValidationError({"field": ["Недопустимое значение."]})


class CrashView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    def get(self, request: Request) -> Response:
        raise RuntimeError("secret internal details")


class PaginatedView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    def get(self, request: Request) -> Response:
        pagination = ApiPageNumberPagination()
        items: list[JsonValue] = list(range(30))
        page = pagination.paginate_queryset(items, request, view=self)
        assert page is not None
        return pagination.get_paginated_response(page)


urlpatterns = [
    path("protected/", ProtectedView.as_view()),
    path("admin-only/", AdminOnlyView.as_view()),
    path("validation-error/", ValidationErrorView.as_view()),
    path("crash/", CrashView.as_view()),
    path("paginated/", PaginatedView.as_view()),
]
