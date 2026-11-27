"""Encrypt connector credentials at rest (Fernet). Never log plaintext tokens."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _fernet() -> Fernet:
    settings = get_settings()
    # Derive a stable 32-byte url-safe key from the configured secret.
    digest = hashlib.sha256(settings.connector_credentials_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("credential_decrypt_failed") from exc


def token_hint(token: str) -> str:
    """Short non-secret hint for UI (last 4 chars)."""
    cleaned = token.strip()
    if len(cleaned) <= 4:
        return "****"
    return f"…{cleaned[-4:]}"
