import pytest
from django.test import Client, override_settings

from apps.users.infrastructure.models import User


def test_unknown_route_returns_error_envelope(client: Client) -> None:
    response = client.get("/api/v1/does-not-exist/")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "Ресурс не найден.",
            "details": None,
        }
    }


@override_settings(ROOT_URLCONF="tests.urls")
def test_anonymous_request_returns_401(client: Client) -> None:
    response = client.get("/protected/")

    assert response.status_code == 401
    assert response["WWW-Authenticate"] == "Session"
    body = response.json()
    assert body["error"]["code"] == "not_authenticated"
    assert body["error"]["details"] is None


@override_settings(ROOT_URLCONF="tests.urls")
@pytest.mark.django_db
def test_non_admin_request_returns_403(client: Client) -> None:
    user = User.objects.create_user("manager@example.com", "password123")
    client.force_login(user)

    response = client.get("/admin-only/")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


@override_settings(ROOT_URLCONF="tests.urls")
def test_validation_error_returns_details(client: Client) -> None:
    response = client.post("/validation-error/")

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "validation_error",
            "message": "Переданные данные некорректны.",
            "details": {"field": ["Недопустимое значение."]},
        }
    }


@override_settings(ROOT_URLCONF="tests.urls")
def test_unhandled_exception_returns_generic_500(client: Client) -> None:
    client.raise_request_exception = False

    response = client.get("/crash/")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "Внутренняя ошибка сервера.",
            "details": None,
        }
    }
    assert b"secret internal details" not in response.content


@override_settings(ROOT_URLCONF="tests.urls")
def test_pagination_uses_envelope_and_limits_page_size(client: Client) -> None:
    response = client.get("/paginated/?page=2&page_size=10")

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == list(range(10, 20))
    assert body["meta"] == {
        "pagination": {
            "page": 2,
            "page_size": 10,
            "total_items": 30,
            "total_pages": 3,
        }
    }
