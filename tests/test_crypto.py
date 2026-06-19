"""Tests for transparent secret encryption (server/core/crypto.py)."""

import pytest
from cryptography.fernet import Fernet

import server.core.crypto as crypto


@pytest.fixture(autouse=True)
def _clear_fernet_cache():
    crypto._fernet.cache_clear()
    yield
    crypto._fernet.cache_clear()


def test_passthrough_without_key(monkeypatch):
    monkeypatch.delenv("TOKEN_ENCRYPTION_KEY", raising=False)
    assert crypto.encrypt("hello") == "hello"
    assert crypto.decrypt("hello") == "hello"


def test_roundtrip_with_key(monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    enc = crypto.encrypt("s3cret")
    assert enc.startswith("enc:v1:")
    assert enc != "s3cret"
    assert crypto.decrypt(enc) == "s3cret"


def test_legacy_plaintext_passthrough_with_key(monkeypatch):
    """Rows written before a key was set (no prefix) must still read back."""
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    assert crypto.decrypt("legacy-plain") == "legacy-plain"


def test_empty_and_none(monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    assert crypto.encrypt("") == ""
    assert crypto.encrypt(None) is None
    assert crypto.decrypt(None) is None


def test_double_encrypt_is_idempotent(monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    enc = crypto.encrypt("x")
    assert crypto.encrypt(enc) == enc  # already-encrypted values are not re-wrapped
