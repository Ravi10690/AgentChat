"""Transparent encryption-at-rest for secrets stored in SQLite.

OAuth access/refresh tokens and custom-connector client secrets are encrypted
with Fernet (AES-128-CBC + HMAC) before being written to the database, and
decrypted on read.

The key is read from the ``TOKEN_ENCRYPTION_KEY`` env var (a urlsafe-base64
32-byte Fernet key — generate one with
``python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"``).

Backwards/forwards compatible:
  - If no key is set, encryption is a no-op (values stored as plaintext) so
    development setups and the test suite work without configuration.
  - Encrypted values carry an ``enc:v1:`` prefix, so plaintext rows written
    before a key was configured continue to decrypt as-is.
"""

import os
from functools import lru_cache
from typing import Optional

from agent.logger import get_logger

log = get_logger("server.crypto")

_PREFIX = "enc:v1:"


@lru_cache(maxsize=1)
def _fernet():
    """Return a cached Fernet instance, or None if no key is configured."""
    key = os.getenv("TOKEN_ENCRYPTION_KEY")
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet
        return Fernet(key.encode() if isinstance(key, str) else key)
    except Exception as exc:  # invalid key → fail safe to plaintext, but warn loudly
        log.error("Invalid TOKEN_ENCRYPTION_KEY (%s) — secrets will NOT be encrypted", exc)
        return None


def encrypt(value: Optional[str]) -> Optional[str]:
    """Encrypt a string for storage. No-op (passthrough) when no key is set."""
    if not value:
        return value
    if value.startswith(_PREFIX):
        return value  # already encrypted
    f = _fernet()
    if f is None:
        return value
    return _PREFIX + f.encrypt(value.encode()).decode()


def decrypt(value: Optional[str]) -> Optional[str]:
    """Decrypt a stored string. Plaintext (un-prefixed) values pass through."""
    if not value or not value.startswith(_PREFIX):
        return value
    f = _fernet()
    if f is None:
        log.error("Encrypted value found but TOKEN_ENCRYPTION_KEY is not set — cannot decrypt")
        return value
    try:
        return f.decrypt(value[len(_PREFIX):].encode()).decode()
    except Exception as exc:
        log.error("Failed to decrypt stored secret: %s", exc)
        return value
