"""Demo auth helpers — HMAC bearer tokens + PBKDF2 password hashes.

Prototype security only. Not suitable for production.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings

_PBKDF2_ITERATIONS = 120_000
_TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12 hours


@dataclass(frozen=True)
class AuthPrincipal:
    user_id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    role: str
    display_name: str
    organization_name: str


def hash_password(password: str, *, salt: str | None = None) -> str:
    """Return `iterations$salt$hash` using PBKDF2-HMAC-SHA256."""
    salt_value = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_value.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    )
    return f"{_PBKDF2_ITERATIONS}${salt_value}${digest.hex()}"

def verify_password(password: str, password_hash: str) -> bool:
    try:
        iterations_s, salt, expected = password_hash.split("$", 2)
        iterations = int(iterations_s)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(digest.hex(), expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    pad = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + pad)


def create_access_token(principal: AuthPrincipal) -> str:
    settings = get_settings()
    payload: dict[str, Any] = {
        "sub": str(principal.user_id),
        "org": str(principal.organization_id),
        "email": principal.email,
        "role": principal.role,
        "name": principal.display_name,
        "org_name": principal.organization_name,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.demo_secret_key.encode("utf-8"),
        body.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{body}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> AuthPrincipal:
    settings = get_settings()
    try:
        body, sig = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("malformed_token") from exc

    expected = hmac.new(
        settings.demo_secret_key.encode("utf-8"),
        body.encode("ascii"),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(_b64url_encode(expected), sig):
        raise ValueError("invalid_signature")

    payload = json.loads(_b64url_decode(body))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("token_expired")

    return AuthPrincipal(
        user_id=uuid.UUID(payload["sub"]),
        organization_id=uuid.UUID(payload["org"]),
        email=payload["email"],
        role=payload["role"],
        display_name=payload.get("name", payload["email"]),
        organization_name=payload.get("org_name", ""),
    )
