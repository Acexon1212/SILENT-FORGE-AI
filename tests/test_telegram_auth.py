# ruff: noqa: I001
import hashlib
import hmac
import json
from urllib.parse import urlencode

import pytest

from silent_forge.telegram_auth import TelegramAuthError, validate_init_data


BOT_TOKEN = "123456:TEST_TOKEN"


def make_init_data(*, auth_date=1_700_000_000, user_id=42):
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAE-test",
        "user": json.dumps({"id": user_id, "first_name": "Test", "username": "tester"}, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_valid_init_data_returns_minimal_identity():
    result = validate_init_data(make_init_data(), BOT_TOKEN, now=1_700_000_010)
    assert result["user"] == {
        "id": 42,
        "first_name": "Test",
        "username": "tester",
        "language_code": None,
    }


def test_invalid_hash_is_rejected():
    data = make_init_data().replace("AAE-test", "tampered")
    with pytest.raises(TelegramAuthError, match="signature"):
        validate_init_data(data, BOT_TOKEN, now=1_700_000_010)


def test_expired_init_data_is_rejected():
    with pytest.raises(TelegramAuthError, match="expired"):
        validate_init_data(make_init_data(), BOT_TOKEN, now=1_700_100_000)


def test_duplicate_fields_are_rejected():
    with pytest.raises(TelegramAuthError, match="duplicate"):
        validate_init_data(make_init_data() + "&auth_date=1700000000", BOT_TOKEN, now=1_700_000_010)


def test_missing_bot_token_is_rejected():
    with pytest.raises(TelegramAuthError, match="not configured"):
        validate_init_data(make_init_data(), "", now=1_700_000_010)
