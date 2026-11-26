"""Demo utilities — reset seed data (admin only). No paid services."""

from __future__ import annotations

from pydantic import BaseModel

from fastapi import APIRouter

from app.core.deps import CurrentPrincipal
from app.core.errors import AppError
from app.models import UserRole

router = APIRouter()


class DemoResetResponse(BaseModel):
    status: str
    message: str


def run_demo_seed() -> None:
    """Import seed lazily so tests can monkeypatch this function."""
    from scripts.seed import seed

    seed()


@router.post("/reset", response_model=DemoResetResponse)
def reset_demo(principal: CurrentPrincipal) -> DemoResetResponse:
    """Re-run deterministic seed (clears demo orgs and recreates). Admin only."""
    if principal.role != UserRole.ADMIN.value:
        raise AppError(403, "forbidden", "Only admin can reset demo data")
    run_demo_seed()
    return DemoResetResponse(
        status="ok",
        message=(
            "Demo data reset. Sign in again if needed "
            "(demo@insights.example.com / demo)."
        ),
    )
