import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.users.domain.exceptions import (
    InvalidTelegramInviteError,
    TelegramAlreadyLinkedError,
    TelegramIdAlreadyLinkedError,
    TelegramNotConfiguredError,
)
from apps.users.infrastructure.models import TelegramInvite, User

TOKEN_BYTES = 32


@dataclass(frozen=True)
class CreatedTelegramInvite:
    invite: TelegramInvite
    raw_token: str
    invite_url: str


def hash_telegram_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def normalize_bot_username(value: str) -> str:
    return value.strip().lstrip("@")


def build_invite_url(bot_username: str, raw_token: str) -> str:
    return f"https://t.me/{bot_username}?start={raw_token}"


def create_telegram_invite(*, user: User) -> CreatedTelegramInvite:
    bot_username = normalize_bot_username(str(settings.TELEGRAM_BOT_USERNAME))
    if not bot_username:
        raise TelegramNotConfiguredError("Не задано имя Telegram-бота.")

    ttl_hours = int(settings.TELEGRAM_INVITE_TTL_HOURS)
    if ttl_hours <= 0:
        raise TelegramNotConfiguredError("Некорректный срок действия приглашения.")

    raw_token = secrets.token_urlsafe(TOKEN_BYTES)
    token_hash = hash_telegram_token(raw_token)
    now = timezone.now()

    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        TelegramInvite.objects.filter(
            user=locked_user,
            used_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=now,
        ).update(revoked_at=now)
        invite = TelegramInvite.objects.create(
            user=locked_user,
            token_hash=token_hash,
            expires_at=now + timedelta(hours=ttl_hours),
        )

    return CreatedTelegramInvite(
        invite=invite,
        raw_token=raw_token,
        invite_url=build_invite_url(bot_username, raw_token),
    )


def link_telegram_account(*, raw_token: str, telegram_id: int) -> User:
    token_hash = hash_telegram_token(raw_token)
    now = timezone.now()

    try:
        with transaction.atomic():
            invite = (
                TelegramInvite.objects.select_for_update()
                .select_related("user")
                .filter(token_hash=token_hash)
                .first()
            )
            if (
                invite is None
                or invite.used_at is not None
                or invite.revoked_at is not None
                or invite.expires_at <= now
            ):
                raise InvalidTelegramInviteError("Приглашение недействительно или истекло.")

            user = User.objects.select_for_update().get(pk=invite.user_id)
            if user.telegram_id is not None:
                raise TelegramAlreadyLinkedError("Пользователь уже привязал Telegram.")
            if User.objects.filter(telegram_id=telegram_id).exclude(pk=user.pk).exists():
                raise TelegramIdAlreadyLinkedError(
                    "Этот Telegram уже привязан к другому пользователю."
                )

            user.telegram_id = telegram_id
            user.save(update_fields=["telegram_id"])
            invite.used_at = now
            invite.save(update_fields=["used_at"])
            return user
    except IntegrityError as exc:
        raise TelegramIdAlreadyLinkedError(
            "Этот Telegram уже привязан к другому пользователю."
        ) from exc
