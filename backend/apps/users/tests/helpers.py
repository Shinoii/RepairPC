from django.urls import reverse
from rest_framework.test import APIClient

from apps.users.domain.roles import UserRole
from apps.users.infrastructure.models import User


def ensure_csrf_cookie(client: APIClient) -> str:
    if "csrftoken" not in client.cookies or not client.cookies["csrftoken"].value:
        response = client.get(reverse("auth-csrf"))
        assert response.status_code == 204
    token = str(client.cookies["csrftoken"].value)
    assert token
    return token


def authenticate_with_csrf(client: APIClient, user: User) -> APIClient:
    client.force_login(user)
    token = ensure_csrf_cookie(client)
    client.credentials(HTTP_X_CSRFTOKEN=token)
    return client


def create_user(
    email: str,
    *,
    password: str = "strong-password-123",
    role: str = UserRole.EXECUTOR.value,
    full_name: str = "",
    is_active: bool = True,
) -> User:
    return User.objects.create_user(
        email=email,
        password=password,
        role=role,
        full_name=full_name,
        is_active=is_active,
    )
