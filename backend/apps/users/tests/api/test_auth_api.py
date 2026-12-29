import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.users.domain.roles import UserRole
from apps.users.tests.helpers import authenticate_with_csrf, create_user, ensure_csrf_cookie


@pytest.mark.django_db
def test_csrf_endpoint_sets_cookie_with_expected_attributes() -> None:
    client = APIClient(enforce_csrf_checks=True)

    response = client.get(reverse("auth-csrf"))

    assert response.status_code == 204
    cookie = response.cookies["csrftoken"]
    assert cookie.value
    assert not bool(cookie["httponly"])
    assert str(cookie["samesite"]) == "Lax"
    assert bool(cookie["secure"]) is False


@pytest.mark.django_db
@override_settings(CSRF_COOKIE_SECURE=True, SESSION_COOKIE_SECURE=True)
def test_auth_cookies_are_secure_when_configured() -> None:
    user = create_user("secure@example.com")
    client = APIClient(enforce_csrf_checks=True)

    csrf_response = client.get(reverse("auth-csrf"))
    csrf_cookie = csrf_response.cookies["csrftoken"]
    assert bool(csrf_cookie["secure"]) is True

    login_response = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=str(csrf_cookie.value),
    )

    assert login_response.status_code == 200
    session_cookie = login_response.cookies["sessionid"]
    assert bool(session_cookie["httponly"]) is True
    assert str(session_cookie["samesite"]) == "Lax"
    assert bool(session_cookie["secure"]) is True


@pytest.mark.django_db
def test_login_requires_csrf_token() -> None:
    user = create_user("manager@example.com")
    client = APIClient(enforce_csrf_checks=True)
    ensure_csrf_cookie(client)

    response = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "strong-password-123"},
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


@pytest.mark.django_db
def test_login_me_and_logout_flow() -> None:
    create_user("manager@example.com", role=UserRole.MANAGER.value, full_name="Мария")
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = ensure_csrf_cookie(client)

    login_response = client.post(
        reverse("auth-login"),
        {"email": "  MANAGER@Example.com ", "password": "strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert login_response.status_code == 200
    body = login_response.json()
    assert body["data"]["email"] == "manager@example.com"
    assert body["data"]["full_name"] == "Мария"
    assert body["data"]["role"] == UserRole.MANAGER.value
    assert "password" not in body["data"]

    session_cookie = login_response.cookies["sessionid"]
    assert bool(session_cookie["httponly"]) is True
    assert str(session_cookie["samesite"]) == "Lax"
    assert bool(session_cookie["secure"]) is False

    me_response = client.get(reverse("auth-me"))
    assert me_response.status_code == 200
    assert me_response.json()["data"]["email"] == "manager@example.com"

    rotated_csrf = str(client.cookies["csrftoken"].value)
    logout_without_csrf = client.post(reverse("auth-logout"))
    assert logout_without_csrf.status_code == 403

    logout_response = client.post(reverse("auth-logout"), HTTP_X_CSRFTOKEN=rotated_csrf)
    assert logout_response.status_code == 204
    assert client.get(reverse("auth-me")).status_code == 401


@pytest.mark.django_db
def test_login_rejects_invalid_and_inactive_credentials() -> None:
    active_user = create_user("active@example.com")
    inactive_user = create_user("inactive@example.com", is_active=False)
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = ensure_csrf_cookie(client)

    wrong_password = client.post(
        reverse("auth-login"),
        {"email": active_user.email, "password": "wrong-password"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert wrong_password.status_code == 401
    assert wrong_password.json()["error"]["code"] == "authentication_failed"

    inactive_login = client.post(
        reverse("auth-login"),
        {"email": inactive_user.email, "password": "strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert inactive_login.status_code == 401


@pytest.mark.django_db
def test_login_validates_payload() -> None:
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = ensure_csrf_cookie(client)

    response = client.post(
        reverse("auth-login"),
        {"email": "not-an-email", "password": ""},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert "email" in body["error"]["details"]
    assert "password" in body["error"]["details"]


@pytest.mark.django_db
def test_me_and_logout_require_authentication() -> None:
    client = APIClient(enforce_csrf_checks=True)

    me_response = client.get(reverse("auth-me"))
    assert me_response.status_code == 401
    assert me_response["WWW-Authenticate"] == "Session"

    logout_response = client.post(reverse("auth-logout"))
    assert logout_response.status_code == 401


@pytest.mark.django_db
def test_authenticated_request_requires_csrf_for_unsafe_methods() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(admin)
    ensure_csrf_cookie(client)

    response = client.patch(
        reverse("user-detail", args=[admin.pk]),
        {"full_name": "Новое имя"},
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


@pytest.mark.django_db
def test_authenticated_client_helper_can_call_protected_endpoint() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.get(reverse("auth-me"))

    assert response.status_code == 200
    assert response.json()["data"]["email"] == admin.email
