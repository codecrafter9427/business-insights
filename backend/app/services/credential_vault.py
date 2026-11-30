"""Encrypt connector credentials at rest (Fernet). Never log plaintext tokens."""

from __future__ import annotations

import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

# Reject these when CONNECTORS_ENABLED=true (demo placeholders / documented examples).
_DEFAULT_OR_WEAK_KEYS = frozenset(
    {
        "insights-connector-dev-key-change-me",
        "replace-me-long-secret",
        "change-me",
        "secret",
        "password",
        "connector-key",
    }
)

_MIN_KEY_LENGTH = 24


class ConnectorCredentialsKeyError(ValueError):
    """Raised when connectors are enabled with an unsafe vault key."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_connector_credentials_key(key: str | None = None) -> str:
    """Fail-closed vault key check for connector mode.

    Requires a non-default secret of sufficient length. Call when
    ``connectors_enabled`` is true (startup and mutation paths).
    """
    settings = get_settings()
    raw = (key if key is not None else settings.connector_credentials_key) or ""
    cleaned = raw.strip()
    if not cleaned:
        raise ConnectorCredentialsKeyError(
            "connector_credentials_key_missing",
            "CONNECTOR_CREDENTIALS_KEY is required when CONNECTORS_ENABLED=true.",
        )
    if len(cleaned) < _MIN_KEY_LENGTH:
        raise ConnectorCredentialsKeyError(
            "connector_credentials_key_too_short",
            f"CONNECTOR_CREDENTIALS_KEY must be at least {_MIN_KEY_LENGTH} characters "
            "when CONNECTORS_ENABLED=true.",
        )
    lowered = cleaned.lower()
    if lowered in _DEFAULT_OR_WEAK_KEYS:
        raise ConnectorCredentialsKeyError(
            "connector_credentials_key_insecure",
            "CONNECTOR_CREDENTIALS_KEY must not use a documented default/placeholder "
            "when CONNECTORS_ENABLED=true.",
        )
    # Reject obvious placeholders even if longer than the documented examples.
    if re.search(r"(change-?me|replace-?me|your-?secret|todo|placeholder)", lowered):
        raise ConnectorCredentialsKeyError(
            "connector_credentials_key_insecure",
            "CONNECTOR_CREDENTIALS_KEY looks like a placeholder; set a unique secret.",
        )
    return cleaned


def assert_connectors_vault_ready() -> None:
    """No-op when connectors are off; validate key when on."""
    if get_settings().connectors_enabled:
        validate_connector_credentials_key()


def _fernet() -> Fernet:
    settings = get_settings()
    # Derive a stable 32-byte url-safe key from the configured secret.
    digest = hashlib.sha256(settings.connector_credentials_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    assert_connectors_vault_ready()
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
