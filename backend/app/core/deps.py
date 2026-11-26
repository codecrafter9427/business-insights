"""FastAPI dependencies — DB session, current user, org scope, roles."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from typing import Annotated, Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.security import AuthPrincipal, decode_access_token
from app.models import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def get_current_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> AuthPrincipal:
    if credentials is None or not credentials.credentials:
        raise AppError(401, "unauthorized", "Authentication required")
    try:
        return decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise AppError(401, "invalid_token", "Invalid or expired access token") from exc


CurrentPrincipal = Annotated[AuthPrincipal, Depends(get_current_principal)]


def get_current_user(
    db: DbSession,
    principal: CurrentPrincipal,
) -> User:
    user = db.get(User, principal.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "user_inactive", "User not found or inactive")
    if user.organization_id != principal.organization_id:
        raise AppError(403, "org_mismatch", "Token organization does not match user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_same_org(entity_org_id: uuid.UUID, principal: AuthPrincipal) -> None:
    if entity_org_id != principal.organization_id:
        raise AppError(404, "not_found", "Resource not found")


def require_roles(*roles: str) -> Callable[[CurrentPrincipal], AuthPrincipal]:
    allowed = set(roles)

    def _checker(principal: CurrentPrincipal) -> AuthPrincipal:
        if principal.role not in allowed:
            raise AppError(
                403,
                "forbidden",
                f"Role '{principal.role}' cannot perform this action",
            )
        return principal

    return _checker


RequireMutator = Annotated[
    AuthPrincipal,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.ANALYST.value)),
]
