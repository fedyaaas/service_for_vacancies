import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify():
    hashed = hash_password("secret123")
    assert hashed != "secret123"
    assert verify_password("secret123", hashed)
    assert not verify_password("wrong-password", hashed)


def test_hash_is_salted():
    assert hash_password("secret123") != hash_password("secret123")


def test_token_roundtrip():
    assert decode_access_token(create_access_token(42)) == 42


def test_garbage_token():
    assert decode_access_token("garbage") is None


def test_token_with_wrong_secret(monkeypatch):
    token = create_access_token(1)
    monkeypatch.setattr(
        settings, "secret_key", "another-secret-key-0123456789-abcdefghij"
    )
    assert decode_access_token(token) is None


def test_expired_token(monkeypatch):
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    assert decode_access_token(create_access_token(1)) is None


def make_raw_token(payload: dict) -> str:
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


@pytest.mark.parametrize(
    "payload", [{}, {"sub": ""}, {"sub": "abc"}, {"sub": "12a"}, {"sub": "0"}]
)
def test_token_with_bad_subject(payload):
    assert decode_access_token(make_raw_token(payload)) is None
