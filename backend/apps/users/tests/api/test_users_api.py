import hashlib
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.users.domain.roles import UserRole
from apps.users.infrastructure.models import TelegramInvite, User
from apps.users.tests.helpers import authenticate_with_csrf, create_user, ensure_csrf_cookie


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "url_name", "has_pk", "payload"),
    [
        ("get", "user-list", False, None),
        (
            "post",
            "user-list",
            False,
            {
                "email": "created-by-admin@example.com",
                "full_name": "Новый",
                "role": UserRole.EXECUTOR.value,
                "password": "strong-password-123",
            },
        ),
        ("get", "user-detail", True, None),
        ("patch", "user-detail", True, {"full_name": "Изменено"}),
        ("post", "user-telegram-invite", True, None),
        ("delete", "user-telegram-unlink", True, None),
    ],
)
def test_user_management_requires_admin_role(
    method: str,
    url_name: str,
    has_pk: bool,
    payload: dict[str, object] | None,
) -> None:
    target = create_user("target@example.com")
    path = reverse(url_name, args=[target.pk]) if has_pk else reverse(url_name)

    anonymous = APIClient(enforce_csrf_checks=True)
    anonymous_response = getattr(anonymous, method)(path, data=payload, format="json")
    assert anonymous_response.status_code == 401

    for role in (UserRole.MANAGER.value, UserRole.EXECUTOR.value):
        actor = create_user(f"{role}-actor@example.com", role=role)
        client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), actor)
        response = getattr(client, method)(path, data=payload, format="json")
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "permission_denied"


@pytest.mark.django_db
def test_admin_can_list_users_with_pagination_filters_and_ordering() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    create_user("manager@example.com", role=UserRole.MANAGER.value, full_name="Иван Менеджер")
    create_user(
        "executor@example.com",
        role=UserRole.EXECUTOR.value,
        full_name="Пётр Исполнитель",
        is_active=False,
    )
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.get(reverse("user-list"), {"page": 1, "page_size": 2})
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) == 2
    assert body["meta"]["pagination"] == {
        "page": 1,
        "page_size": 2,
        "total_items": 3,
        "total_pages": 2,
    }

    filtered = client.get(
        reverse("user-list"),
        {"role": UserRole.MANAGER.value, "search": "Иван", "ordering": "-email"},
    )
    assert filtered.status_code == 200
    assert [user["email"] for user in filtered.json()["data"]] == ["manager@example.com"]

    inactive = client.get(reverse("user-list"), {"is_active": "false"})
    assert inactive.status_code == 200
    assert [user["email"] for user in inactive.json()["data"]] == ["executor@example.com"]

    ordered = client.get(reverse("user-list"), {"ordering": "-email"})
    assert ordered.status_code == 200
    emails = [user["email"] for user in ordered.json()["data"]]
    assert emails == sorted(emails, reverse=True)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"role": "unknown"}, "role"),
        ({"is_active": "maybe"}, "is_active"),
        ({"ordering": "password"}, "ordering"),
    ],
)
def test_list_rejects_invalid_filters(params: dict[str, str], field: str) -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.get(reverse("user-list"), params)

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert field in body["error"]["details"]


@pytest.mark.django_db
def test_admin_can_create_user_and_validation_errors_are_reported() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    created_response = client.post(
        reverse("user-list"),
        {
            "email": "  New.User@Example.com ",
            "full_name": "Новый сотрудник",
            "role": UserRole.MANAGER.value,
            "password": "very-strong-password-123",
        },
        format="json",
    )

    assert created_response.status_code == 201
    data = created_response.json()["data"]
    assert data["email"] == "new.user@example.com"
    assert data["full_name"] == "Новый сотрудник"
    assert data["role"] == UserRole.MANAGER.value
    assert data["is_active"] is True
    assert data["telegram_linked"] is False
    assert data["telegram_id"] is None
    assert "password" not in data
    assert User.objects.filter(email="new.user@example.com").exists()

    duplicate = client.post(
        reverse("user-list"),
        {
            "email": "new.user@example.com",
            "full_name": "Дубликат",
            "role": UserRole.EXECUTOR.value,
            "password": "very-strong-password-123",
        },
        format="json",
    )
    assert duplicate.status_code == 400
    assert "email" in duplicate.json()["error"]["details"]

    weak = client.post(
        reverse("user-list"),
        {
            "email": "weak@example.com",
            "full_name": "Слабый пароль",
            "role": UserRole.EXECUTOR.value,
            "password": "123",
        },
        format="json",
    )
    assert weak.status_code == 400
    assert "password" in weak.json()["error"]["details"]


@pytest.mark.django_db
def test_admin_can_update_and_block_user() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com", role=UserRole.EXECUTOR.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.patch(
        reverse("user-detail", args=[target.pk]),
        {"full_name": "Обновлённое имя", "role": UserRole.MANAGER.value},
        format="json",
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["full_name"] == "Обновлённое имя"
    assert data["role"] == UserRole.MANAGER.value

    blocked_response = client.patch(
        reverse("user-detail", args=[target.pk]),
        {"is_active": False},
        format="json",
    )
    assert blocked_response.status_code == 200
    assert blocked_response.json()["data"]["is_active"] is False

    target.refresh_from_db()
    assert target.is_active is False


@pytest.mark.django_db
def test_update_requires_at_least_one_field_and_unknown_user_returns_404() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com")
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    empty_patch = client.patch(
        reverse("user-detail", args=[target.pk]),
        {},
        format="json",
    )
    assert empty_patch.status_code == 400
    assert empty_patch.json()["error"]["code"] == "validation_error"

    missing = client.get(reverse("user-detail", args=[999999]))
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


@pytest.mark.django_db
def test_last_active_admin_is_protected_from_demotion_and_blocking() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    demote = client.patch(
        reverse("user-detail", args=[admin.pk]),
        {"role": UserRole.MANAGER.value},
        format="json",
    )
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "last_admin_protected"

    block = client.patch(
        reverse("user-detail", args=[admin.pk]),
        {"is_active": False},
        format="json",
    )
    assert block.status_code == 409
    assert block.json()["error"]["code"] == "last_admin_protected"

    admin.refresh_from_db()
    assert admin.role == UserRole.ADMIN.value
    assert admin.is_active is True


@pytest.mark.django_db
def test_admin_protection_allows_changes_when_another_active_admin_exists() -> None:
    first_admin = create_user("first-admin@example.com", role=UserRole.ADMIN.value)
    second_admin = create_user("second-admin@example.com", role=UserRole.ADMIN.value)
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), second_admin)

    demote_first = client.patch(
        reverse("user-detail", args=[first_admin.pk]),
        {"role": UserRole.MANAGER.value},
        format="json",
    )
    assert demote_first.status_code == 200

    block_last = client.patch(
        reverse("user-detail", args=[second_admin.pk]),
        {"is_active": False},
        format="json",
    )
    assert block_last.status_code == 409

    block_manager = client.patch(
        reverse("user-detail", args=[first_admin.pk]),
        {"is_active": False},
        format="json",
    )
    assert block_manager.status_code == 200


@pytest.mark.django_db
@override_settings(TELEGRAM_BOT_USERNAME="repair_pc_test_bot", TELEGRAM_INVITE_TTL_HOURS=24)
def test_admin_generates_telegram_invite_and_previous_invite_is_revoked() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com")
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    first_response = client.post(reverse("user-telegram-invite", args=[target.pk]))
    assert first_response.status_code == 200
    first_data = first_response.json()["data"]
    assert first_data["invite_url"].startswith("https://t.me/repair_pc_test_bot?start=")
    first_token = parse_qs(urlparse(first_data["invite_url"]).query)["start"][0]
    assert len(first_token) >= 32
    expires_at = datetime.fromisoformat(first_data["expires_at"])
    assert timedelta(hours=23) < expires_at - timezone.now() < timedelta(hours=25)

    first_invite = TelegramInvite.objects.get(user=target)
    assert first_invite.token_hash == hashlib.sha256(first_token.encode("utf-8")).hexdigest()
    assert first_token not in first_invite.token_hash
    assert first_invite.revoked_at is None
    assert first_invite.used_at is None

    second_response = client.post(reverse("user-telegram-invite", args=[target.pk]))
    assert second_response.status_code == 200
    second_token = parse_qs(urlparse(second_response.json()["data"]["invite_url"]).query)["start"][
        0
    ]
    assert second_token != first_token

    first_invite.refresh_from_db()
    assert first_invite.revoked_at is not None
    active_invites = TelegramInvite.objects.filter(
        user=target,
        used_at__isnull=True,
        revoked_at__isnull=True,
    )
    assert active_invites.count() == 1
    assert (
        active_invites.get().token_hash == hashlib.sha256(second_token.encode("utf-8")).hexdigest()
    )


@pytest.mark.django_db
@override_settings(TELEGRAM_BOT_USERNAME="@repair_pc_test_bot", TELEGRAM_INVITE_TTL_HOURS=2)
def test_invite_ttl_is_configurable_and_username_is_normalized() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com")
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.post(reverse("user-telegram-invite", args=[target.pk]))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["invite_url"].startswith("https://t.me/repair_pc_test_bot?start=")
    expires_at = datetime.fromisoformat(data["expires_at"])
    assert timedelta(minutes=110) < expires_at - timezone.now() < timedelta(minutes=130)


@pytest.mark.django_db
@override_settings(TELEGRAM_BOT_USERNAME="")
def test_invite_returns_503_when_telegram_bot_is_not_configured() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com")
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    response = client.post(reverse("user-telegram-invite", args=[target.pk]))

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "telegram_not_configured"


@pytest.mark.django_db
def test_admin_can_unlink_telegram_account() -> None:
    admin = create_user("admin@example.com", role=UserRole.ADMIN.value)
    target = create_user("target@example.com")
    target.telegram_id = 123456789
    target.save(update_fields=["telegram_id"])
    client = authenticate_with_csrf(APIClient(enforce_csrf_checks=True), admin)

    first = client.delete(reverse("user-telegram-unlink", args=[target.pk]))
    assert first.status_code == 204
    target.refresh_from_db()
    assert target.telegram_id is None

    second = client.delete(reverse("user-telegram-unlink", args=[target.pk]))
    assert second.status_code == 204

    missing = client.delete(reverse("user-telegram-unlink", args=[999999]))
    assert missing.status_code == 404


@pytest.mark.django_db
def test_blocked_user_cannot_login_through_login_endpoint() -> None:
    user = create_user("blocked@example.com", is_active=False)
    client = APIClient(enforce_csrf_checks=True)
    token = ensure_csrf_cookie(client)

    response = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "strong-password-123"},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )

    assert response.status_code == 401
