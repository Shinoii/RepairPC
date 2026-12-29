import pytest
from django.test import Client
from django.urls import reverse

from apps.users.domain.roles import UserRole
from apps.users.infrastructure.forms import UserCreationForm
from apps.users.infrastructure.models import User


@pytest.mark.django_db
def test_create_user_normalizes_email_and_hashes_password() -> None:
    user = User.objects.create_user("  User@Example.COM ", "password123")

    assert user.email == "user@example.com"
    assert user.role == UserRole.EXECUTOR.value
    assert user.check_password("password123")
    assert user.is_staff is False


@pytest.mark.django_db
def test_create_superuser_assigns_admin_role() -> None:
    user = User.objects.create_superuser("admin@example.com", "password123")

    assert user.role == UserRole.ADMIN.value
    assert user.is_staff is True
    assert user.is_superuser is True


@pytest.mark.django_db
def test_admin_creation_form_creates_custom_user() -> None:
    form = UserCreationForm(
        data={
            "email": "new-user@example.com",
            "full_name": "Новый пользователь",
            "role": UserRole.MANAGER.value,
            "password1": "strong-password-123",
            "password2": "strong-password-123",
        }
    )

    assert form.is_valid(), form.errors
    user = form.save()

    assert user.email == "new-user@example.com"
    assert user.role == UserRole.MANAGER.value
    assert user.check_password("strong-password-123")


@pytest.mark.django_db
def test_admin_add_user_page_renders(admin_client: Client) -> None:
    response = admin_client.get(reverse("admin:users_user_add"))

    assert response.status_code == 200
    assert "email" in response.content.decode()
