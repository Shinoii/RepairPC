import hashlib

from apps.users.application.telegram import (
    build_invite_url,
    hash_telegram_token,
    normalize_bot_username,
)


def test_hash_telegram_token_uses_sha256() -> None:
    raw_token = "sample-token"

    assert hash_telegram_token(raw_token) == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    assert len(hash_telegram_token(raw_token)) == 64


def test_normalize_bot_username_strips_spaces_and_at_sign() -> None:
    assert normalize_bot_username("  @repair_pc_bot ") == "repair_pc_bot"
    assert normalize_bot_username("repair_pc_bot") == "repair_pc_bot"


def test_build_invite_url_uses_telegram_start_parameter() -> None:
    assert (
        build_invite_url("repair_pc_bot", "secret-token")
        == "https://t.me/repair_pc_bot?start=secret-token"
    )
