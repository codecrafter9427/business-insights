"""Demo login against seeded org-scoped users — not production auth."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.deps import CurrentPrincipal, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.security import AuthPrincipal, create_access_token, verify_password
from app.models import AuditEvent, Organization, User

router = APIRouter()


class DemoLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class DemoUserOut(BaseModel):
    id: str
    email: str
    role: str
    display_name: str
    organization_id: str
    organization: str


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: DemoUserOut


class MeResponse(BaseModel):
    user: DemoUserOut


def _user_out(user: User, org: Organization) -> DemoUserOut:
    return DemoUserOut(
        id=str(user.id),
        email=user.email,
        role=user.role,
        display_name=user.display_name,
        organization_id=str(user.organization_id),
        organization=org.name,
    )


@router.post("/demo-login", response_model=DemoLoginResponse)
def demo_login(body: DemoLoginRequest, db: DbSession) -> DemoLoginResponse:
    settings = get_settings()
    if not settings.demo_auth_enabled:
        raise AppError(403, "demo_auth_disabled", "Demo authentication is disabled")

    email = body.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user is None or not verify_password(body.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Invalid demo credentials")

    org = db.get(Organization, user.organization_id)
    if org is None or not org.is_active:
        raise AppError(403, "org_inactive", "Organization is inactive")

    principal = AuthPrincipal(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        role=user.role,
        display_name=user.display_name,
        organization_name=org.name,
    )
    token = create_access_token(principal)

    db.add(
        AuditEvent(
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="auth.demo_login",
            entity_type="user",
            entity_id=user.id,
            details={"email": user.email, "role": user.role},
        )
    )
    db.commit()

    return DemoLoginResponse(access_token=token, user=_user_out(user, org))


@router.get("/me", response_model=MeResponse)
def me(db: DbSession, user: CurrentUser, principal: CurrentPrincipal) -> MeResponse:
    org = db.get(Organization, principal.organization_id)
    if org is None:
        raise AppError(404, "org_not_found", "Organization not found")
    return MeResponse(user=_user_out(user, org))
