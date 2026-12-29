from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    EXECUTOR = "executor"


ROLE_CHOICES: list[tuple[str, str]] = [
    (UserRole.ADMIN.value, "Администратор"),
    (UserRole.MANAGER.value, "Менеджер"),
    (UserRole.EXECUTOR.value, "Исполнитель"),
]
