"""Demo login placeholder — not production auth."""

from pydantic import BaseModel, EmailStr

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.errors import AppError

router = APIRouter()


class DemoLoginRequest(BaseModel):
    email: EmailStr
    password: str


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


@router.post("/demo-login", response_model=DemoLoginResponse)
def demo_login(body: DemoLoginRequest) -> DemoLoginResponse:
    settings = get_settings()
    if not settings.demo_auth_enabled:
        raise AppError(403, "demo_auth_disabled", "Demo authentication is disabled")
    if body.email != settings.demo_user_email or body.password != settings.demo_user_password:
        raise AppError(401, "invalid_credentials", "Invalid demo credentials")
    return DemoLoginResponse(
        access_token="demo-token-insights-scaffold",
        user={
            "email": body.email,
            "role": "admin",
            "organization": "Demo Insights Org",
        },
    )
