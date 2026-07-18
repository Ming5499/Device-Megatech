import pytest
from jose import jwt

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    verify_password,
)


def test_hash_password_and_verify_roundtrip():
    hashed = hash_password("MySecret123!")
    assert hashed != "MySecret123!"
    assert verify_password("MySecret123!", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_create_and_decode_access_token():
    token = create_access_token(employee_id="abc-123", role="HR")
    payload = decode_access_token(token)
    assert payload["sub"] == "abc-123"
    assert payload["role"] == "HR"


def test_access_token_uses_hs256_and_secret_key():
    token = create_access_token(employee_id="abc-123", role="HR")
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert payload["sub"] == "abc-123"


def test_generate_refresh_token_returns_raw_and_hash():
    raw, hashed = generate_refresh_token()
    assert raw != hashed
    assert len(hashed) == 64  # sha256 hex digest length
