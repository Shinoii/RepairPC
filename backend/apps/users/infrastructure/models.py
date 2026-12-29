from typing import ClassVar, TypedDict, Unpack

__all__ = ["TelegramInvite", "User", "UserManager"]

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from apps.users.domain.roles import ROLE_CHOICES, UserRole


class UserExtraFields(TypedDict, total=False):
    full_name: str
    role: str
    is_active: bool
    is_staff: bool
    is_superuser: bool


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Unpack[UserExtraFields],
    ) -> User:
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email).strip().lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Unpack[UserExtraFields],
    ) -> User:
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", UserRole.ADMIN.value)
        if not extra_fields.get("is_staff"):
            raise ValueError("Superuser must have is_staff=True.")
        if not extra_fields.get("is_superuser"):
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None  # type: ignore[assignment]
    email = models.EmailField("Email", unique=True)
    full_name = models.CharField("ФИО", max_length=255, blank=True)
    role = models.CharField(
        "Роль",
        max_length=20,
        choices=ROLE_CHOICES,
        default=UserRole.EXECUTOR.value,
    )
    telegram_id = models.BigIntegerField("Telegram ID", unique=True, null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[UserManager] = UserManager()

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering: ClassVar[list[str]] = ["email"]

    def __str__(self) -> str:
        return self.email


class TelegramInvite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="telegram_invites",
        verbose_name="Пользователь",
    )
    token_hash = models.CharField("Хеш токена", max_length=64, unique=True)
    expires_at = models.DateTimeField("Действует до")
    used_at = models.DateTimeField("Использован", null=True, blank=True)
    revoked_at = models.DateTimeField("Отозван", null=True, blank=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Приглашение Telegram"
        verbose_name_plural = "Приглашения Telegram"
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user.email} — {self.created_at:%d.%m.%Y %H:%M}"
