"""Telegram Mini App init-data validation.

Never trust user fields from the browser until the HMAC and auth_date are verified.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

MAX_AUTH_AGE_SECONDS = 86_400
MAX_FUTURE_SKEW_SECONDS = 30


class TelegramAuthError(ValueError):
    """Telegram init data is missing, expired, or has an invalid signature."""


def validate_init_data(
    init_data: str,
    bot_token: str,
    *,
    now: int | None = None,
    max_age_seconds: int = MAX_AUTH_AGE_SECONDS,
) -> dict:
    if not bot_token:
        raise TelegramAuthError("Telegram authentication is not configured.")
    if not init_data or len(init_data) > 16_384:
        raise TelegramAuthError("Telegram init data is missing or too large.")

    pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    fields: dict[str, str] = {}
    for key, value in pairs:
        if key in fields:
            raise TelegramAuthError("Telegram init data contains duplicate fields.")
        fields[key] = value

    received_hash = fields.get("hash", "")
    if len(received_hash) != 64:
        raise TelegramAuthError("Telegram init data has no valid hash.")

    check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(fields.items())
        if key not in {"hash", "signature"}
    )
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key, check_string.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramAuthError("Telegram init data signature is invalid.")

    try:
        auth_date = int(fields["auth_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TelegramAuthError("Telegram auth_date is missing or invalid.") from exc

    current_time = int(time.time()) if now is None else now
    age = current_time - auth_date
    if age < -MAX_FUTURE_SKEW_SECONDS or age > max_age_seconds:
        raise TelegramAuthError("Telegram init data has expired.")

    try:
        user = json.loads(fields["user"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise TelegramAuthError("Telegram user data is missing or invalid.") from exc
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise TelegramAuthError("Telegram user identity is invalid.")

    return {
        "user": {
            "id": user["id"],
            "first_name": user.get("first_name", ""),
            "username": user.get("username"),
            "language_code": user.get("language_code"),
        },
        "auth_date": auth_date,
    }
