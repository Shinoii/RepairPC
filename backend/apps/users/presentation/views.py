from typing import cast

from django.contrib.auth import login, logout
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.application.auth import authenticate_user
from apps.users.application.telegram import create_telegram_invite
from apps.users.application.users import create_user, unlink_telegram, update_user
from apps.users.domain.exceptions import LastAdminProtectedError, TelegramNotConfiguredError
from apps.users.infrastructure.models import User
from apps.users.presentation.filters import apply_user_filters
from apps.users.presentation.permissions import IsAdminRole
from apps.users.presentation.serializers import (
    LoginSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from common.api.authentication import SessionAuthentication
from common.api.responses import error_response, success_response
from common.api.types import JsonValue


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    @extend_schema(responses={204: None})
    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(APIView):
    authentication_classes: list[type[BaseAuthentication]] = []  # noqa: RUF012
    permission_classes: list[type[BasePermission]] = [AllowAny]  # noqa: RUF012

    @extend_schema(request=LoginSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        # APIView bypasses Django's global CSRF middleware, so enforce the token explicitly.
        SessionAuthentication().enforce_csrf(request)

        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = cast(dict[str, object], serializer.validated_data)
        user = authenticate_user(
            request._request,
            email=str(validated["email"]),
            password=str(validated["password"]),
        )
        if user is None:
            response = error_response(
                code="authentication_failed",
                message="Не удалось аутентифицироваться.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
            response["WWW-Authenticate"] = "Session"
            return response

        login(request._request, user)
        return success_response(cast(JsonValue, UserSerializer(user).data))


class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        user = cast(User, request.user)
        return success_response(cast(JsonValue, UserSerializer(user).data))


class UserListCreateView(generics.GenericAPIView):  # type: ignore[type-arg]
    permission_classes: list[type[BasePermission]] = [IsAdminRole]  # noqa: RUF012
    serializer_class = UserSerializer

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        queryset = apply_user_filters(
            User.objects.all(),
            search=request.query_params.get("search"),
            role=request.query_params.get("role"),
            is_active=request.query_params.get("is_active"),
            ordering=request.query_params.get("ordering"),
        )
        page = self.paginate_queryset(queryset)
        assert page is not None
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(cast(list[JsonValue], serializer.data))

    @extend_schema(request=UserCreateSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = cast(dict[str, object], serializer.validated_data)
        user = create_user(
            email=str(validated["email"]),
            full_name=str(validated.get("full_name", "")),
            role=str(validated["role"]),
            password=str(validated["password"]),
        )
        return success_response(
            cast(JsonValue, UserSerializer(user).data),
            status_code=status.HTTP_201_CREATED,
        )


class UserDetailView(generics.GenericAPIView):  # type: ignore[type-arg]
    permission_classes: list[type[BasePermission]] = [IsAdminRole]  # noqa: RUF012
    serializer_class = UserUpdateSerializer

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, pk: int) -> Response:
        user = get_object_or_404(User, pk=pk)
        return success_response(cast(JsonValue, UserSerializer(user).data))

    @extend_schema(
        request=UserUpdateSerializer,
        responses={200: OpenApiTypes.OBJECT, 409: OpenApiTypes.OBJECT},
    )
    def patch(self, request: Request, pk: int) -> Response:
        user = get_object_or_404(User, pk=pk)
        serializer = UserUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        validated = cast(dict[str, object], serializer.validated_data)
        try:
            updated = update_user(
                user=user,
                full_name=cast(str | None, validated.get("full_name")),
                role=cast(str | None, validated.get("role")),
                is_active=cast(bool | None, validated.get("is_active")),
            )
        except LastAdminProtectedError as exc:
            return error_response(
                code="last_admin_protected",
                message=str(exc),
                status_code=status.HTTP_409_CONFLICT,
            )
        return success_response(cast(JsonValue, UserSerializer(updated).data))


class TelegramInviteView(APIView):
    permission_classes: list[type[BasePermission]] = [IsAdminRole]  # noqa: RUF012

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT, 503: OpenApiTypes.OBJECT})
    def post(self, request: Request, pk: int) -> Response:
        user = get_object_or_404(User, pk=pk)
        try:
            created = create_telegram_invite(user=user)
        except TelegramNotConfiguredError as exc:
            return error_response(
                code="telegram_not_configured",
                message=str(exc),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return success_response(
            {
                "invite_url": created.invite_url,
                "expires_at": created.invite.expires_at.isoformat(),
            }
        )


class TelegramUnlinkView(APIView):
    permission_classes: list[type[BasePermission]] = [IsAdminRole]  # noqa: RUF012

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk: int) -> Response:
        user = get_object_or_404(User, pk=pk)
        unlink_telegram(user=user)
        return Response(status=status.HTTP_204_NO_CONTENT)
