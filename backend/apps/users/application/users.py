from django.db import transaction

from apps.users.domain.exceptions import LastAdminProtectedError
from apps.users.domain.roles import UserRole
from apps.users.infrastructure.models import User


def create_user(*, email: str, full_name: str, role: str, password: str) -> User:
    return User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name,
        role=role,
    )


def update_user(
    *,
    user: User,
    full_name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> User:
    with transaction.atomic():
        active_admin_ids = list(
            User.objects.select_for_update()
            .filter(role=UserRole.ADMIN.value, is_active=True)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        locked_user = User.objects.select_for_update().get(pk=user.pk)

        new_role = locked_user.role if role is None else role
        new_is_active = locked_user.is_active if is_active is None else is_active

        remains_active_admin = new_role == UserRole.ADMIN.value and new_is_active
        if (
            locked_user.pk in active_admin_ids
            and not remains_active_admin
            and len(active_admin_ids) <= 1
        ):
            raise LastAdminProtectedError(
                "Нельзя снять роль или заблокировать последнего активного администратора."
            )

        if full_name is not None:
            locked_user.full_name = full_name
        locked_user.role = new_role
        locked_user.is_active = new_is_active
        locked_user.save(update_fields=["full_name", "role", "is_active"])
        return locked_user


def unlink_telegram(*, user: User) -> User:
    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        locked_user.telegram_id = None
        locked_user.save(update_fields=["telegram_id"])
        return locked_user
