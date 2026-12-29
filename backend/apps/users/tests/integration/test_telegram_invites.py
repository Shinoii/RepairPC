import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import close_old_connections, connection
from django.utils import timezone

from apps.users.application.telegram import (
    create_telegram_invite,
    hash_telegram_token,
    link_telegram_account,
)
from apps.users.application.users import unlink_telegram
from apps.users.domain.exceptions import (
    InvalidTelegramInviteError,
    TelegramAlreadyLinkedError,
    TelegramIdAlreadyLinkedError,
    TelegramNotConfiguredError,
)
from apps.users.infrastructure.models import TelegramInvite, User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def telegram_settings(settings: object) -> None:
    settings.TELEGRAM_BOT_USERNAME = "test_bot"  # type: ignore[attr-defined]
    settings.TELEGRAM_INVITE_TTL_HOURS = 24  # type: ignore[attr-defined]


def _make_user(email: str = "user@example.com") -> User:
    return User.objects.create_user(email=email, password="strong-password-123")


def test_invite_creation_stores_only_hash_and_sets_expiry() -> None:
    user = _make_user()
    before = timezone.now()

    created = create_telegram_invite(user=user)

    invite = created.invite
    assert invite.user_id == user.pk
    assert invite.token_hash == hashlib.sha256(created.raw_token.encode("utf-8")).hexdigest()
    assert invite.token_hash == hash_telegram_token(created.raw_token)
    assert created.raw_token not in invite.token_hash
    assert created.invite_url == f"https://t.me/test_bot?start={created.raw_token}"
    assert before + timedelta(hours=23, minutes=59) < invite.expires_at
    assert invite.expires_at < before + timedelta(hours=24, minutes=1)
    assert invite.used_at is None
    assert invite.revoked_at is None


def test_new_invite_revokes_previous_active_invite() -> None:
    user = _make_user()

    first = create_telegram_invite(user=user)
    second = create_telegram_invite(user=user)

    first.invite.refresh_from_db()
    second.invite.refresh_from_db()
    assert first.invite.revoked_at is not None
    assert second.invite.revoked_at is None
    assert first.invite.token_hash != second.invite.token_hash


def test_link_telegram_account_consumes_token_once() -> None:
    user = _make_user()
    created = create_telegram_invite(user=user)

    linked = link_telegram_account(raw_token=created.raw_token, telegram_id=987654321)

    assert linked.pk == user.pk
    assert linked.telegram_id == 987654321
    created.invite.refresh_from_db()
    assert created.invite.used_at is not None

    with pytest.raises(InvalidTelegramInviteError):
        link_telegram_account(raw_token=created.raw_token, telegram_id=987654321)


def test_expired_invite_is_rejected_without_consuming() -> None:
    user = _make_user()
    created = create_telegram_invite(user=user)
    created.invite.expires_at = timezone.now() - timedelta(seconds=1)
    created.invite.save(update_fields=["expires_at"])

    with pytest.raises(InvalidTelegramInviteError):
        link_telegram_account(raw_token=created.raw_token, telegram_id=111)

    user.refresh_from_db()
    created.invite.refresh_from_db()
    assert user.telegram_id is None
    assert created.invite.used_at is None


def test_revoked_and_unknown_invites_are_rejected() -> None:
    user = _make_user()
    first = create_telegram_invite(user=user)
    second = create_telegram_invite(user=user)

    with pytest.raises(InvalidTelegramInviteError):
        link_telegram_account(raw_token=first.raw_token, telegram_id=111)

    with pytest.raises(InvalidTelegramInviteError):
        link_telegram_account(raw_token="unknown-token", telegram_id=111)

    user.refresh_from_db()
    assert user.telegram_id is None
    second.invite.refresh_from_db()
    assert second.invite.used_at is None


def test_link_rejects_user_already_linked_without_consuming_token() -> None:
    user = _make_user()
    user.telegram_id = 111
    user.save(update_fields=["telegram_id"])
    created = create_telegram_invite(user=user)

    with pytest.raises(TelegramAlreadyLinkedError):
        link_telegram_account(raw_token=created.raw_token, telegram_id=222)

    created.invite.refresh_from_db()
    assert created.invite.used_at is None


def test_link_rejects_telegram_id_owned_by_another_user_without_consuming_token() -> None:
    owner = _make_user("owner@example.com")
    owner.telegram_id = 555
    owner.save(update_fields=["telegram_id"])
    user = _make_user("user@example.com")
    created = create_telegram_invite(user=user)

    with pytest.raises(TelegramIdAlreadyLinkedError):
        link_telegram_account(raw_token=created.raw_token, telegram_id=555)

    user.refresh_from_db()
    created.invite.refresh_from_db()
    assert user.telegram_id is None
    assert created.invite.used_at is None


def test_unlink_allows_linking_again() -> None:
    user = _make_user()
    first = create_telegram_invite(user=user)
    link_telegram_account(raw_token=first.raw_token, telegram_id=777)

    unlinked = unlink_telegram(user=user)
    assert unlinked.telegram_id is None

    second = create_telegram_invite(user=user)
    linked = link_telegram_account(raw_token=second.raw_token, telegram_id=888)
    assert linked.telegram_id == 888


def test_invite_creation_requires_positive_ttl(settings: object) -> None:
    settings.TELEGRAM_INVITE_TTL_HOURS = 0  # type: ignore[attr-defined]
    user = _make_user()

    with pytest.raises(TelegramNotConfiguredError):
        create_telegram_invite(user=user)


@pytest.mark.django_db(transaction=True)
def test_concurrent_link_telegram_account_is_atomic() -> None:
    user = _make_user("race@example.com")
    created = create_telegram_invite(user=user)
    raw_token = created.raw_token

    barrier = threading.Barrier(2)
    results: list[str] = []
    lock = threading.Lock()

    def worker() -> None:
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            link_telegram_account(raw_token=raw_token, telegram_id=123456)
            outcome = "linked"
        except InvalidTelegramInviteError:
            outcome = "invalid"
        finally:
            connection.close()
        with lock:
            results.append(outcome)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(worker), executor.submit(worker)]
        for future in futures:
            future.result(timeout=15)

    assert sorted(results) == ["invalid", "linked"]
    user.refresh_from_db()
    created.invite.refresh_from_db()
    assert user.telegram_id == 123456
    assert created.invite.used_at is not None
    assert TelegramInvite.objects.filter(user=user, used_at__isnull=False).count() == 1
